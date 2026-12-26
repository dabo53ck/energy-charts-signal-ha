"""Data update coordinator for the Energy-Charts Signal integration."""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Any, NamedTuple, Protocol

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
    UpdateFailedUnreachable,
)
from homeassistant.util import dt as dt_util

from .api import (
    EcsClient,
    EcsError,
    EcsRateLimitError,
    EcsServerError,
    EcsUnavailableError,
    Interval,
    PriceForecast,
    PriceInterval,
    SignalForecast,
    SourceForecast,
    SourceInterval,
)
from .const import (
    CONF_COUNTRY,
    CONF_POSTAL_CODE,
    CONF_PRICE_ZONE,
    DOMAIN,
    PRICE_NEXT_DAY_HOUR,
    PRICE_REFRESH,
    PRICE_ZONES,
    UPDATE_INTERVAL,
)
from .window import Window, best_window, end_of_next_24h, option_duration

_LOGGER = logging.getLogger(__name__)

# The forecast is kept in .storage: after a restart the current interval is
# known even when the first fetch fails.
STORAGE_VERSION = 1
# Seconds between a fetch and writing it; a pending write is done when Home
# Assistant stops.
STORAGE_SAVE_DELAY = 10
# Intervals that ended longer ago than this are dropped.
KEEP_PAST = timedelta(hours=24)

ISSUE_SIGNAL_DEPRECATED = "signal_deprecated"
ISSUE_SOURCES_DEPRECATED = "sources_deprecated"
ISSUE_PRICE_DEPRECATED = "price_deprecated"


def _iso(value: datetime | None) -> str:
    """A time for the log."""
    return "unknown" if value is None else value.isoformat()


def storage_key(entry_id: str) -> str:
    """The .storage key of the forecast of one config entry."""
    return f"{DOMAIN}.{entry_id}"


class _Timed(Protocol):
    @property
    def start(self) -> datetime: ...  # pragma: no cover

    @property
    def end(self) -> datetime: ...  # pragma: no cover


def _at[T: _Timed](items: Iterable[T], when: datetime) -> T | None:
    for item in items:
        if item.start <= when < item.end:
            return item
    return None


@dataclass(frozen=True, slots=True)
class CountryData:
    """What the entities of one country show."""

    intervals: tuple[Interval, ...] = ()
    # The newest forecast taken over.
    generated_at: datetime | None = None
    substitute: bool = False
    sources: tuple[SourceInterval, ...] = ()
    # True while the last fetch of the solar and wind shares failed.
    sources_failed: bool = False
    # Day-ahead prices of the bidding zone, when the option is on. The zone
    # is kept with them: after a change of zone the old prices are dropped.
    prices: tuple[PriceInterval, ...] = ()
    price_zone: str | None = None
    price_currency: str | None = None
    price_license: str | None = None
    prices_failed: bool = False

    def interval_at(self, when: datetime) -> Interval | None:
        """The interval that contains ``when``."""
        return _at(self.intervals, when)

    def intervals_from(self, when: datetime) -> tuple[Interval, ...]:
        """The interval containing ``when`` and all later ones."""
        return tuple(item for item in self.intervals if item.end > when)

    def intervals_ahead(self, now: datetime, end: datetime) -> tuple[Interval, ...]:
        """The intervals that start after ``now`` and before ``end``."""
        return tuple(item for item in self.intervals if now < item.start < end)

    def source_at(self, when: datetime) -> SourceInterval | None:
        """The solar and wind shares of the interval that contains ``when``."""
        return _at(self.sources, when)

    def sources_from(self, when: datetime) -> tuple[SourceInterval, ...]:
        """The solar and wind shares from the current interval on."""
        return tuple(item for item in self.sources if item.end > when)

    def price_at(self, when: datetime) -> PriceInterval | None:
        """The price of the interval that contains ``when``."""
        return _at(self.prices, when)

    def prices_from(self, when: datetime) -> tuple[PriceInterval, ...]:
        """The prices from the current interval on."""
        return tuple(item for item in self.prices if item.end > when)

    @property
    def prices_end(self) -> datetime | None:
        """End of the last known price."""
        return self.prices[-1].end if self.prices else None

    @property
    def forecast_end(self) -> datetime | None:
        """End of the last interval of the signal forecast."""
        return self.intervals[-1].end if self.intervals else None


def merge_signal(
    old: CountryData, new: SignalForecast, now: datetime
) -> tuple[tuple[Interval, ...], datetime | None]:
    """Combine the kept intervals with a new answer.

    The API sits behind caches that at times answer with an older forecast
    than the one before (``generated_at`` jumps back and forth within
    seconds). An older answer only adds intervals that are not known yet;
    a newer one replaces the values of the intervals it has. Intervals only
    the old forecast has (the past ones, mostly) are kept.
    """
    older = (
        new.generated_at is not None
        and old.generated_at is not None
        and new.generated_at < old.generated_at
    )
    merged = {item.start: item for item in old.intervals}
    for item in new.intervals:
        if not older or item.start not in merged:
            merged[item.start] = item
    generated = (
        old.generated_at if older or new.generated_at is None else new.generated_at
    )
    return _recent(merged.values(), now), generated


def price_in_use(hass: HomeAssistant, except_entry_id: str) -> bool:
    """True when another entry of the integration has the price turned on."""
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.entry_id == except_entry_id:
            continue
        country = str(entry.data.get(CONF_COUNTRY, ""))
        if entry.options.get(CONF_PRICE_ZONE) in PRICE_ZONES.get(country, ()):
            return True
    return False


class PriceState(NamedTuple):
    """The price fields of CountryData after an update."""

    prices: tuple[PriceInterval, ...] = ()
    zone: str | None = None
    currency: str | None = None
    license: str | None = None
    failed: bool = False


def merge_prices(
    old: Iterable[PriceInterval], new: PriceForecast, now: datetime
) -> tuple[PriceInterval, ...]:
    """New prices replace kept ones of the same interval; others are kept."""
    merged = {item.start: item for item in old}
    merged.update((item.start, item) for item in new.intervals)
    return _recent(merged.values(), now)


def merge_sources(
    old: Iterable[SourceInterval], new: SourceForecast, now: datetime
) -> tuple[SourceInterval, ...]:
    """New shares replace kept ones of the same interval; others are kept."""
    merged = {item.start: item for item in old}
    merged.update((item.start, item) for item in new.intervals)
    return _recent(merged.values(), now)


def _recent[T: _Timed](items: Iterable[T], now: datetime) -> tuple[T, ...]:
    return tuple(
        sorted(
            (item for item in items if item.end > now - KEEP_PAST),
            key=lambda item: item.start,
        )
    )


def _to_stored(data: CountryData, window: Window | None = None) -> dict[str, Any]:
    return {
        # The greenest window the entities showed, so a running one is kept
        # across a restart. Older versions ignore it.
        "window": None
        if window is None
        else {
            "start": window.start.isoformat(),
            "end": window.end.isoformat(),
            "share": window.share,
        },
        "generated_at": None
        if data.generated_at is None
        else data.generated_at.isoformat(),
        "substitute": data.substitute,
        "intervals": [
            {
                "start": item.start.isoformat(),
                "end": item.end.isoformat(),
                "share": item.share,
                "signal": item.signal,
            }
            for item in data.intervals
        ],
        "sources": [
            {
                "start": item.start.isoformat(),
                "end": item.end.isoformat(),
                "solar": item.solar,
                "wind_onshore": item.wind_onshore,
                "wind_offshore": item.wind_offshore,
                "renewable": item.renewable,
            }
            for item in data.sources
        ],
        "prices": [
            {
                "start": item.start.isoformat(),
                "end": item.end.isoformat(),
                "price": item.price,
            }
            for item in data.prices
        ],
        "price_zone": data.price_zone,
        "price_currency": data.price_currency,
        "price_license": data.price_license,
    }


def _opt_float(value: Any) -> float | None:
    return None if value is None else float(value)


def _from_stored(data: Mapping[str, Any]) -> CountryData:
    """Rebuild a stored forecast; raises KeyError/TypeError/ValueError."""
    generated = data["generated_at"]
    return CountryData(
        intervals=tuple(
            Interval(
                start=datetime.fromisoformat(item["start"]),
                end=datetime.fromisoformat(item["end"]),
                share=float(item["share"]),
                signal=None if item["signal"] is None else int(item["signal"]),
            )
            for item in data["intervals"]
        ),
        generated_at=None if generated is None else datetime.fromisoformat(generated),
        substitute=bool(data["substitute"]),
        sources=tuple(
            SourceInterval(
                start=datetime.fromisoformat(item["start"]),
                end=datetime.fromisoformat(item["end"]),
                solar=_opt_float(item["solar"]),
                wind_onshore=_opt_float(item["wind_onshore"]),
                wind_offshore=_opt_float(item["wind_offshore"]),
                # Missing in forecasts stored by v0.1.0-rc.4 and older.
                renewable=_opt_float(item.get("renewable")),
            )
            for item in data["sources"]
        ),
        # Missing in forecasts stored by v0.3.0-rc.4 and older.
        prices=tuple(
            PriceInterval(
                start=datetime.fromisoformat(item["start"]),
                end=datetime.fromisoformat(item["end"]),
                price=float(item["price"]),
            )
            for item in data.get("prices", ())
        ),
        price_zone=data.get("price_zone"),
        price_currency=data.get("price_currency"),
        price_license=data.get("price_license"),
    )


def _window_from_stored(data: Mapping[str, Any]) -> Window | None:
    """The stored greenest window, if there is a valid one."""
    value = data.get("window")
    if not isinstance(value, Mapping):
        return None
    try:
        return Window(
            start=datetime.fromisoformat(value["start"]),
            end=datetime.fromisoformat(value["end"]),
            share=float(value["share"]),
        )
    except KeyError, TypeError, ValueError:
        return None


@dataclass(slots=True)
class EcsRuntimeData:
    """Objects that live as long as the config entry is loaded."""

    coordinator: EcsCoordinator


type EcsConfigEntry = ConfigEntry[EcsRuntimeData]


def _outage_hint(err: EcsError) -> str:
    """Where the problem likely is, for the log line about a failed update."""
    if isinstance(err, EcsServerError):
        return " (an outage at Energy-Charts, not a problem of the integration)"
    if isinstance(err, EcsUnavailableError):
        return (
            " (no answer: if the internet connection of Home Assistant works, "
            "this is an outage at Energy-Charts)"
        )
    return ""


class EcsCoordinator(DataUpdateCoordinator[CountryData]):
    """Fetches the forecast of one country every 15 minutes."""

    config_entry: EcsConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: EcsConfigEntry, client: EcsClient
    ) -> None:
        """Set up the coordinator for ``entry``."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {entry.data[CONF_COUNTRY]}",
            update_interval=UPDATE_INTERVAL,
        )
        self._client = client
        self._failing = False
        # Whether the current failure was logged as a warning or an error; an
        # outage is only logged at info level.
        self._warned = False
        # Whether the last signal request got an answer; None before the first.
        self._api_reachable: bool | None = None
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, storage_key(entry.entry_id)
        )
        self._window: Window | None = None
        # When the prices were last asked for, successful or not, and whether
        # that try failed or brought no price ahead: then the next try waits
        # the hour. Kept here, not in the data, so it outlasts UpdateFailed.
        self._price_tried: datetime | None = None
        self._price_failed = False

    @property
    def country(self) -> str:
        """The API code of the country."""
        country: str = self.config_entry.data[CONF_COUNTRY]
        return country

    @property
    def postal_code(self) -> str | None:
        """The postal code from the options, if any."""
        value = self.config_entry.options.get(CONF_POSTAL_CODE)
        return value if isinstance(value, str) and value else None

    @property
    def price_zone(self) -> str | None:
        """The bidding zone from the options, if the price is turned on."""
        zone = self.config_entry.options.get(CONF_PRICE_ZONE)
        return zone if zone in PRICE_ZONES.get(self.country, ()) else None

    @property
    def window_duration(self) -> timedelta:
        """Length of the greenest window, from the options."""
        return option_duration(self.config_entry.options)

    def greenest_window(self, now: datetime) -> Window | None:
        """The window of the set length with the highest share ahead.

        Windows start at the start of an interval from now on and within
        the next 24 hours, so the binary sensor turns on at a boundary, when
        the entities update. Once a window has started it is kept until its
        end, even if a newer forecast finds a better one later: an appliance
        started at its beginning is running by then.
        """
        data = self.data
        duration = self.window_duration
        kept = self._window
        found: Window | None
        if (
            kept is not None
            and kept.contains(now)
            and kept.end - kept.start == duration
        ):
            found = self._refreshed(data, kept)
        else:
            found = best_window(
                data.intervals,
                first_start=now,
                latest_start=end_of_next_24h(now),
                duration=duration,
            )
        if found != kept:
            self._window = found
            self._store.async_delay_save(
                lambda: _to_stored(self.data, self._window), STORAGE_SAVE_DELAY
            )
        return found

    @staticmethod
    def _refreshed(data: CountryData, kept: Window) -> Window:
        """The kept window with its share from the newest forecast."""
        newer = best_window(
            data.intervals,
            first_start=kept.start,
            latest_start=kept.start + timedelta(seconds=1),
            duration=kept.end - kept.start,
        )
        return kept if newer is None else newer

    @property
    def api_reachable(self) -> bool | None:
        """False while Energy-Charts does not answer or answers HTTP 5xx."""
        return self._api_reachable

    @property
    def using_previous_forecast(self) -> bool:
        """True while updates fail and the kept forecast is still shown."""
        return (
            self._failing
            and self.data is not None
            and self.data.interval_at(dt_util.utcnow()) is not None
        )

    async def async_load_stored_forecast(self) -> None:
        """Start from the forecast stored before the last restart.

        Call before the first refresh: while the API cannot be reached, the
        stored forecast is shown as long as it covers the current interval.
        """
        stored = await self._store.async_load()
        if stored is None:
            return
        try:
            self.data = _from_stored(stored)
        except (KeyError, TypeError, ValueError) as err:
            _LOGGER.debug("%s: Ignoring the stored forecast: %r", self.country, err)
            return
        self._window = _window_from_stored(stored)
        _LOGGER.debug(
            "%s: Loaded the stored forecast up to %s",
            self.country,
            _iso(self.data.forecast_end),
        )

    async def _async_update_data(self) -> CountryData:
        now = dt_util.utcnow()
        old = self.data if self.data is not None else CountryData()
        try:
            signal = await self._client.get_signal(self.country, self.postal_code)
            self._api_reachable = True
            if not signal.intervals:
                raise EcsError("The API sent no data for this country")
        except EcsError as err:
            self._api_reachable = not isinstance(err, EcsUnavailableError)
            return await self._keep_or_fail(old, now, err)
        self._set_deprecated_issue(ISSUE_SIGNAL_DEPRECATED, signal.deprecated)
        first, last = signal.intervals[0], signal.intervals[-1]
        _LOGGER.debug(
            "%s: Signal generated at %s: %d intervals of %d min from %s to %s, "
            "substitute values: %s",
            self.country,
            _iso(signal.generated_at),
            len(signal.intervals),
            (first.end - first.start) // timedelta(minutes=1),
            _iso(first.start),
            _iso(last.end),
            "yes" if signal.substitute else "no",
        )
        if (
            old.generated_at is not None
            and signal.generated_at is not None
            and signal.generated_at < old.generated_at
        ):
            # The API is cached in several places: answers are not in order.
            _LOGGER.debug(
                "%s: This answer is older than the forecast already known "
                "(generated at %s); it only fills gaps",
                self.country,
                _iso(old.generated_at),
            )
        intervals, generated_at = merge_signal(old, signal, now)
        if not intervals:
            return await self._keep_or_fail(
                old, now, EcsError("The API sent only data older than a day")
            )
        # Only now: an answer with nothing new still counts as failing.
        if self._failing:
            _LOGGER.info("%s: Updates work again", self.country)
            self._failing = False
        self._warned = False
        sources, sources_failed = await self._async_update_sources(old, now)
        price = await self._async_update_prices(old, now)
        data = CountryData(
            intervals=intervals,
            generated_at=generated_at,
            substitute=signal.substitute,
            sources=sources,
            sources_failed=sources_failed,
            prices=price.prices,
            price_zone=price.zone,
            price_currency=price.currency,
            price_license=price.license,
            prices_failed=price.failed,
        )
        _LOGGER.debug(
            "%s: The forecast now covers %s to %s",
            self.country,
            _iso(intervals[0].start),
            _iso(data.forecast_end),
        )
        if data.interval_at(now) is None:
            _LOGGER.debug(
                "%s: The forecast does not cover the current interval, "
                "the entities are unavailable",
                self.country,
            )
        self._store.async_delay_save(
            lambda: _to_stored(data, self._window), STORAGE_SAVE_DELAY
        )
        return data

    async def _async_update_sources(
        self, old: CountryData, now: datetime
    ) -> tuple[tuple[SourceInterval, ...], bool]:
        """Fetch the solar and wind shares; on failure keep the old ones.

        A failure here does not fail the update: the signal is the main
        value, and the solar and wind sensors go unavailable once the kept
        shares no longer cover the current interval.
        """
        try:
            sources = await self._client.get_sources(self.country)
        except EcsError as err:
            _LOGGER.debug(
                "%s: Could not fetch the solar and wind shares, keeping the last "
                "ones: %s",
                self.country,
                err,
            )
            return _recent(old.sources, now), True
        self._set_deprecated_issue(ISSUE_SOURCES_DEPRECATED, sources.deprecated)
        _LOGGER.debug(
            "%s: Solar and wind shares: %d intervals up to %s",
            self.country,
            len(sources.intervals),
            _iso(sources.intervals[-1].end if sources.intervals else None),
        )
        return merge_sources(old.sources, sources, now), False

    def _prices_due(self, kept: PriceState, now: datetime) -> bool:
        """Whether to ask for the prices with this update.

        Once an hour. After an answer with prices ahead also with every
        update once none are ahead any more, and after midday until the next
        day's prices are there. After a failure, or an answer without any
        price ahead (a zone without data), the next try waits the hour.
        """
        # A minute early: updates come every 15 minutes, a little more or
        # less, and the fourth one should count as the hour.
        if (
            self._price_tried is None
            or now - self._price_tried >= PRICE_REFRESH - timedelta(minutes=1)
        ):
            return True
        if self._price_failed:
            return False
        if not kept.prices or kept.prices[-1].end <= now:
            return True
        local = dt_util.as_local(now)
        if local.hour < PRICE_NEXT_DAY_HOUR:
            return False
        # The next day counts as there once the prices reach past its
        # midday. The market day is the CET day: in Portugal and Ireland, or
        # with Home Assistant on UTC, it ends an hour before local midnight.
        tomorrow = dt_util.start_of_local_day(local.date() + timedelta(days=1))
        return kept.prices[-1].end <= tomorrow + timedelta(hours=PRICE_NEXT_DAY_HOUR)

    async def _async_update_prices(self, old: CountryData, now: datetime) -> PriceState:
        """Fetch the day-ahead prices when due; on failure keep the old ones.

        Like the solar and wind shares, a failure here does not fail the
        update. Without a bidding zone no prices are kept, and prices of
        another zone are not kept either.
        """
        zone = self.price_zone
        if zone is None:
            self._delete_price_issue_if_unused()
            return PriceState()
        if old.price_zone == zone:
            kept = PriceState(
                _recent(old.prices, now),
                zone,
                old.price_currency,
                old.price_license,
                old.prices_failed,
            )
        else:
            kept = PriceState(zone=zone)
        if not self._prices_due(kept, now):
            return kept
        self._price_tried = now
        today = dt_util.as_local(now).date()
        try:
            prices = await self._client.get_price(
                zone, today.isoformat(), (today + timedelta(days=1)).isoformat()
            )
        except EcsError as err:
            _LOGGER.debug(
                "%s: Could not fetch the prices of %s, keeping the last ones: %s",
                self.country,
                zone,
                err,
            )
            self._price_failed = True
            return kept._replace(failed=True)
        self._set_deprecated_issue(ISSUE_PRICE_DEPRECATED, prices.deprecated)
        _LOGGER.debug(
            "%s: Prices of %s: %d intervals up to %s",
            self.country,
            zone,
            len(prices.intervals),
            _iso(prices.intervals[-1].end if prices.intervals else None),
        )
        merged = merge_prices(kept.prices, prices, now)
        self._price_failed = not merged or merged[-1].end <= now
        return PriceState(merged, zone, prices.currency, prices.license, False)

    def _delete_price_issue_if_unused(self) -> None:
        """Remove the repair of the price endpoint once no entry uses it."""
        if not price_in_use(self.hass, self.config_entry.entry_id):
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE_PRICE_DEPRECATED)

    async def _keep_or_fail(
        self, old: CountryData, now: datetime, err: EcsError
    ) -> CountryData:
        """Keep showing the last values while they cover the current interval.

        The prices are still fetched: they do not depend on the signal, so
        the price sensors stay available while a price covers now.
        """
        price = await self._async_update_prices(old, now)
        kept = replace(
            old,
            prices=price.prices,
            price_zone=price.zone,
            price_currency=price.currency,
            price_license=price.license,
            prices_failed=price.failed,
        )
        # Energy-Charts being unreachable is expected now and then.
        outage = isinstance(err, EcsUnavailableError)
        if kept.interval_at(now) is not None or kept.price_at(now) is not None:
            if self._failing and (outage or self._warned):
                _LOGGER.debug("%s: Update still failing: %s", self.country, err)
            else:
                _LOGGER.log(
                    logging.INFO if outage else logging.WARNING,
                    "%s: Update failed, %s: %s%s",
                    self.country,
                    "keeping the previous forecast"
                    if kept.interval_at(now) is not None
                    else "only the day-ahead price covers the current interval",
                    err,
                    _outage_hint(err),
                )
                if not outage:
                    self._warned = True
            self._failing = True
            if kept != old:
                self._store.async_delay_save(
                    lambda: _to_stored(kept, self._window), STORAGE_SAVE_DELAY
                )
            return kept
        retry_after = err.retry_after if isinstance(err, EcsRateLimitError) else None
        if isinstance(err, EcsServerError):
            key = "server_error"
        elif isinstance(err, EcsUnavailableError):
            key = "unreachable"
        else:
            key = "update_failed"
        # Home Assistant logs only the first failure in a row: this one stays
        # unseen when it follows an outage, which is logged at info level.
        if not outage:
            if not self.last_update_success and not self._warned:
                _LOGGER.warning("%s: Update failed: %s", self.country, err)
            self._warned = True
        failed = UpdateFailedUnreachable if outage else UpdateFailed
        raise failed(
            translation_domain=DOMAIN,
            translation_key=key,
            translation_placeholders={"error": str(err)},
            retry_after=retry_after,
        ) from err

    def _set_deprecated_issue(self, issue_id: str, deprecated: bool) -> None:
        """Tell the user in Repairs once Energy-Charts announces a shutdown."""
        if deprecated:
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                issue_id,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key=issue_id,
                learn_more_url="https://api.energy-charts.info",
            )
        else:
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)

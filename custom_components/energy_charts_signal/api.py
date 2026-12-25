"""Client for the Energy-Charts API of Fraunhofer ISE.

Kept free of Home Assistant imports. Three endpoints are used, all without
a token:

* ``GET https://api.energy-charts.info/v2/signal?country=<cc>`` returns the
  renewable share of the load in percent and a traffic signal per interval
  (15 minutes, or an hour for some countries), from midnight to the end of
  the forecast.
* ``GET https://api.energy-charts.info/ren_share_forecast?country=<cc>``
  (version 1) returns the solar and wind parts of that share. Its version 2
  answered HTTP 500 for months (checked 2026-11-29 to 2026-12-03).
* ``GET https://api.energy-charts.info/v2/price?bzn=<zone>&start=<day>&end=<day>``
  returns the day-ahead prices of a bidding zone, only when the price is
  turned on in the options. Documented as EUR/MWh, but the Ukrainian zones
  answer in UAH/MWh, so the currency is read from ``unit``. The licence
  differs by zone and is passed on.

Rate limits apply per client IP and endpoint and also depend on the
server load; an exceeded limit is answered with HTTP 429 and
``Retry-After``. The API documentation names 20 requests per minute for
``/signal``. With 27 entries behind one IP, 4 of 27 fetches of
``/ren_share_forecast`` got HTTP 429. The data is licensed CC BY 4.0,
attribution "energy-charts.info".
"""

from __future__ import annotations

import itertools
import logging
import math
import re
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import aiohttp

_LOGGER = logging.getLogger(__name__)

BASE_URL = "https://api.energy-charts.info"
SIGNAL_URL = f"{BASE_URL}/v2/signal"
SOURCES_URL = f"{BASE_URL}/ren_share_forecast"
PRICE_URL = f"{BASE_URL}/v2/price"
DEFAULT_TIMEOUT = 20
MAX_RETRY_AFTER = 3600.0
# Used when an answer does not say how long an interval is.
DEFAULT_INTERVAL = timedelta(minutes=15)

# Traffic signal codes of the API.
SIGNAL_GRID_CONGESTION = -1
SIGNAL_RED = 0
SIGNAL_YELLOW = 1
SIGNAL_GREEN = 2
_SIGNALS = frozenset({SIGNAL_GRID_CONGESTION, SIGNAL_RED, SIGNAL_YELLOW, SIGNAL_GREEN})


class EcsError(Exception):
    """Base class for all client errors."""


class EcsConnectionError(EcsError):
    """API unreachable, timed out or answered with an HTTP error."""


class EcsUnavailableError(EcsConnectionError):
    """No answer from the API: a timeout or no connection."""


class EcsServerError(EcsUnavailableError):
    """The API answered HTTP 5xx: an outage at Energy-Charts."""


class EcsRateLimitError(EcsConnectionError):
    """The API answered HTTP 429; ``retry_after`` is in seconds, if given."""

    def __init__(self, url: str, retry_after: float | None) -> None:
        """Keep how long the API asks to wait."""
        self.retry_after = retry_after
        super().__init__(f"GET {url} answered HTTP 429 (retry after {retry_after})")


class EcsResponseError(EcsError):
    """The answer does not look like an Energy-Charts answer."""


@dataclass(frozen=True, slots=True)
class Interval:
    """One interval of the signal forecast."""

    start: datetime
    end: datetime
    # Renewable share of the load in percent; above 100 when a country
    # makes more renewable power than it uses.
    share: float
    # -1 red (grid congestion), 0 red, 1 yellow, 2 green; None if missing.
    signal: int | None


@dataclass(frozen=True, slots=True)
class SignalForecast:
    """The answer of the signal endpoint for one country."""

    intervals: tuple[Interval, ...]
    generated_at: datetime | None
    # True when the API filled in values from historical data.
    substitute: bool
    # True once the endpoint is announced to be shut down (at least six
    # months ahead).
    deprecated: bool


@dataclass(frozen=True, slots=True)
class SourceInterval:
    """Solar and wind parts of the renewable share in one interval, in percent.

    ``renewable`` is the whole renewable share as this endpoint sends it. For
    the current interval and the forecast it equals the share of the signal;
    only past intervals differ, the signal replaces them with measured values.
    """

    start: datetime
    end: datetime
    solar: float | None
    wind_onshore: float | None
    wind_offshore: float | None
    renewable: float | None = None


@dataclass(frozen=True, slots=True)
class SourceForecast:
    """The answer of the renewable share forecast for one country."""

    intervals: tuple[SourceInterval, ...]
    substitute: bool
    deprecated: bool


# "EUR / MWh"; other units than MWh have not been seen.
_PRICE_UNIT = re.compile(r"\s*([A-Z]{3})\s*/\s*MWh\s*")


@dataclass(frozen=True, slots=True)
class PriceInterval:
    """Day-ahead spot market price of one interval, per MWh."""

    start: datetime
    end: datetime
    price: float


@dataclass(frozen=True, slots=True)
class PriceForecast:
    """The answer of the price endpoint for one bidding zone."""

    intervals: tuple[PriceInterval, ...]
    # ISO 4217 code: EUR for almost all zones, UAH for the Ukrainian ones.
    currency: str
    # The licence differs by zone: CC BY 4.0 for some, private use only for
    # others. Shown as an attribute so users see which applies.
    license: str | None
    deprecated: bool


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)


def _flag(value: Any) -> bool:
    """The API sends flags as booleans or as the strings "true"/"false"."""
    if isinstance(value, str):
        return value.strip().lower() == "true"
    return value is True


def _timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


def _signal(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value if value in _SIGNALS else None


def parse_signal(data: Any) -> SignalForecast:
    """Turn the JSON answer of ``/v2/signal`` into a SignalForecast.

    Points without a share or with an unreadable time are skipped. An
    empty ``data`` list is valid: the API sends it for countries without
    data. Raises ``EcsResponseError`` for an unexpected shape.
    """
    if not isinstance(data, Mapping):
        raise EcsResponseError("Answer is not an object")
    points = data.get("data")
    if not isinstance(points, list):
        raise EcsResponseError("Answer has no data list")
    minutes = data.get("interval_minutes")
    length = (
        timedelta(minutes=minutes)
        if isinstance(minutes, int) and not isinstance(minutes, bool) and minutes > 0
        else DEFAULT_INTERVAL
    )
    intervals: list[Interval] = []
    for point in points:
        if not isinstance(point, Mapping):
            continue
        start = _timestamp(point.get("timestamp"))
        values = point.get("values")
        if start is None or not isinstance(values, Mapping):
            continue
        share = _number(values.get("share"))
        if share is None:
            continue
        start = start.astimezone(UTC)
        intervals.append(
            Interval(
                start=start,
                end=start + length,
                share=share,
                signal=_signal(values.get("signal")),
            )
        )
    attributes = data.get("attributes")
    return SignalForecast(
        intervals=tuple(sorted(intervals, key=lambda item: item.start)),
        generated_at=_timestamp(data.get("generated_at")),
        substitute=_flag(
            attributes.get("substitute") if isinstance(attributes, Mapping) else None
        ),
        deprecated=_flag(data.get("deprecated")),
    )


def _series(data: Mapping[str, Any], key: str) -> Sequence[Any]:
    values = data.get(key)
    return values if isinstance(values, list) else []


def parse_sources(data: Any) -> SourceForecast:
    """Turn the JSON answer of ``/ren_share_forecast`` into a SourceForecast.

    The series are lists parallel to ``unix_seconds``. ``solar_share`` ends
    after the last sunset of the forecast, so it is shorter than the time
    axis: the missing tail counts as 0 %. A missing tail of a wind series
    stays unknown, and ``wind_offshore_share`` is null for countries
    without offshore wind.
    """
    if not isinstance(data, Mapping):
        raise EcsResponseError("Answer is not an object")
    seconds = data.get("unix_seconds")
    if not isinstance(seconds, list) or not all(
        isinstance(item, int) and not isinstance(item, bool) for item in seconds
    ):
        raise EcsResponseError("Answer has no time axis")
    steps = [b - a for a, b in itertools.pairwise(seconds) if b > a]
    length = timedelta(seconds=min(steps)) if steps else DEFAULT_INTERVAL
    solar = _series(data, "solar_share")
    onshore = _series(data, "wind_onshore_share")
    offshore = _series(data, "wind_offshore_share")
    renewable = _series(data, "ren_share")

    def at(series: Sequence[Any], index: int) -> float | None:
        return _number(series[index]) if index < len(series) else None

    intervals = []
    for index, second in enumerate(seconds):
        start = datetime.fromtimestamp(second, UTC)
        intervals.append(
            SourceInterval(
                start=start,
                end=start + length,
                # A missing tail is night, unless the series is missing.
                solar=at(solar, index) if index < len(solar) or not solar else 0.0,
                wind_onshore=at(onshore, index),
                wind_offshore=at(offshore, index),
                renewable=at(renewable, index),
            )
        )
    return SourceForecast(
        intervals=tuple(sorted(intervals, key=lambda item: item.start)),
        substitute=_flag(data.get("substitute")),
        deprecated=_flag(data.get("deprecated")),
    )


def parse_price(data: Any) -> PriceForecast:
    """Turn the JSON answer of ``/v2/price`` into a PriceForecast.

    Points without a price or with an unreadable time are skipped. Raises
    ``EcsResponseError`` for an unexpected shape or unit.
    """
    if not isinstance(data, Mapping):
        raise EcsResponseError("Answer is not an object")
    points = data.get("data")
    if not isinstance(points, list):
        raise EcsResponseError("Answer has no data list")
    unit = data.get("unit")
    if unit is None:
        # The documented unit, for answers that do not name one.
        currency = "EUR"
    else:
        match = _PRICE_UNIT.fullmatch(unit) if isinstance(unit, str) else None
        if match is None:
            raise EcsResponseError(f"Unexpected price unit {unit!r}")
        currency = match.group(1)
    minutes = data.get("interval_minutes")
    length = (
        timedelta(minutes=minutes)
        if isinstance(minutes, int) and not isinstance(minutes, bool) and minutes > 0
        else DEFAULT_INTERVAL
    )
    intervals: list[PriceInterval] = []
    for point in points:
        if not isinstance(point, Mapping):
            continue
        start = _timestamp(point.get("timestamp"))
        values = point.get("values")
        if start is None or not isinstance(values, Mapping):
            continue
        price = _number(values.get("day_ahead_price"))
        if price is None:
            continue
        start = start.astimezone(UTC)
        intervals.append(PriceInterval(start=start, end=start + length, price=price))
    license_text = data.get("license")
    return PriceForecast(
        intervals=tuple(sorted(intervals, key=lambda item: item.start)),
        currency=currency,
        license=license_text if isinstance(license_text, str) else None,
        deprecated=_flag(data.get("deprecated")),
    )


def _retry_after(value: str | None) -> float | None:
    """Seconds from a ``Retry-After`` header; HTTP dates are not used.

    Capped at an hour: a broken header must not stop updates for days.
    """
    if value is None:
        return None
    try:
        seconds = float(value)
    except ValueError:
        return None
    if not math.isfinite(seconds) or seconds < 0:
        return None
    return min(seconds, MAX_RETRY_AFTER)


class EcsClient:
    """Fetches the signal and the renewable share forecast."""

    def __init__(
        self, session: aiohttp.ClientSession, timeout: float = DEFAULT_TIMEOUT
    ) -> None:
        """Use ``session`` for all requests."""
        self._session = session
        self._timeout = aiohttp.ClientTimeout(total=timeout)

    async def get_signal(
        self, country: str, postal_code: str | None = None
    ) -> SignalForecast:
        """Fetch the signal forecast of ``country``.

        ``postal_code`` is sent when given; the API does not use it yet.
        """
        params = {"country": country}
        if postal_code:
            params["postal_code"] = postal_code
        return parse_signal(await self._get(SIGNAL_URL, params))

    async def get_sources(self, country: str) -> SourceForecast:
        """Fetch the solar and wind shares of ``country``."""
        return parse_sources(await self._get(SOURCES_URL, {"country": country}))

    async def get_price(self, zone: str, first: str, last: str) -> PriceForecast:
        """Fetch the day-ahead prices of bidding ``zone``.

        ``first`` and ``last`` are days (``2026-12-03``) in the zone's time
        zone; without ``last`` the API answers only one day, so the next
        day's prices, published around midday, would be missing.
        """
        return parse_price(
            await self._get(PRICE_URL, {"bzn": zone, "start": first, "end": last})
        )

    async def _get(self, url: str, params: dict[str, str]) -> Any:
        # Error texts and the log name the bare URL: the parameters hold the
        # postal code.
        started = time.monotonic()
        try:
            async with self._session.get(
                url, params=params, timeout=self._timeout
            ) as response:
                _LOGGER.debug(
                    "%s: GET %s answered HTTP %s in %.2f s (postal code sent: %s)",
                    params.get("country") or params.get("bzn"),
                    url,
                    response.status,
                    time.monotonic() - started,
                    "yes" if "postal_code" in params else "no",
                )
                if response.status == 429:
                    raise EcsRateLimitError(
                        url, _retry_after(response.headers.get("Retry-After"))
                    )
                if response.status >= 500:
                    raise EcsServerError(f"GET {url} answered HTTP {response.status}")
                if response.status >= 400:
                    raise EcsConnectionError(
                        f"GET {url} answered HTTP {response.status}"
                    )
                try:
                    return await response.json(content_type=None)
                except ValueError as err:
                    raise EcsResponseError("Answer is not valid JSON") from err
        except TimeoutError as err:
            raise EcsUnavailableError(f"GET {url} timed out") from err
        except aiohttp.ClientError as err:
            raise EcsUnavailableError(
                f"GET {url} failed: {type(err).__name__}"
            ) from err

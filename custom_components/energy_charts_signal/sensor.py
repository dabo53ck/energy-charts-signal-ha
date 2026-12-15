"""Sensors: renewable share, traffic signal, the parts of the share, greenest times."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .api import (
    SIGNAL_GREEN,
    SIGNAL_GRID_CONGESTION,
    SIGNAL_RED,
    SIGNAL_YELLOW,
    Interval,
    PriceInterval,
    SourceInterval,
)
from .const import DOMAIN
from .coordinator import EcsConfigEntry, EcsCoordinator
from .entity import (
    EcsEntity,
    end_of_next_24h,
    end_of_today,
    green_run_end,
    local_iso,
)

_LOGGER = logging.getLogger(__name__)

# The sensors of the day-ahead price; removed again when the option is off.
PRICE_KEYS = ("price", "cheapest_today", "cheapest_24h")

PARALLEL_UPDATES = 0

SIGNAL_STATES: dict[int, str] = {
    SIGNAL_GREEN: "green",
    SIGNAL_YELLOW: "yellow",
    SIGNAL_RED: "red",
    SIGNAL_GRID_CONGESTION: "grid_congestion",
}


@dataclass(frozen=True, kw_only=True)
class EcsSourceSensorDescription(SensorEntityDescription):
    """The share of one source (solar, wind, other) in the current interval.

    ``value_fn`` gets the interval and whether the country has offshore wind.
    """

    value_fn: Callable[[SourceInterval, bool], float | None]


def _wind(item: SourceInterval, offshore: bool) -> float | None:
    """Onshore plus offshore wind.

    Unknown while a series the country has lacks a value, so the sum is never
    too low: the offshore series of Portugal ends before the onshore one.
    """
    if item.wind_onshore is None:
        return None
    if item.wind_offshore is None:
        return None if offshore else item.wind_onshore
    return round(item.wind_onshore + item.wind_offshore, 1)


def _other(item: SourceInterval, offshore: bool) -> float | None:
    """The renewable share minus solar and wind: hydro, biomass and the like.

    Unknown while a part is missing. Each part is rounded to one decimal, so
    the difference can come out slightly below 0 when the rest is near 0.
    """
    wind = _wind(item, offshore)
    if item.renewable is None or item.solar is None or wind is None:
        return None
    return max(0.0, round(item.renewable - item.solar - wind, 1))


def _has_offshore(sources: tuple[SourceInterval, ...]) -> bool:
    """False for a country without offshore wind: the API sends null."""
    return any(item.wind_offshore is not None for item in sources)


SOURCE_SENSORS: tuple[EcsSourceSensorDescription, ...] = (
    EcsSourceSensorDescription(
        key="solar_share",
        value_fn=lambda item, _: item.solar,
    ),
    EcsSourceSensorDescription(
        key="wind_share",
        value_fn=_wind,
    ),
    # Details of the wind share, for the few who want them.
    EcsSourceSensorDescription(
        key="wind_onshore_share",
        value_fn=lambda item, _: item.wind_onshore,
        entity_registry_enabled_default=False,
    ),
    EcsSourceSensorDescription(
        key="wind_offshore_share",
        value_fn=lambda item, _: item.wind_offshore,
        entity_registry_enabled_default=False,
    ),
    EcsSourceSensorDescription(
        key="other_share",
        value_fn=_other,
    ),
)


def _signal_state(code: int | None) -> str | None:
    """The state of the traffic signal for a code of the API."""
    return None if code is None else SIGNAL_STATES[code]


def _greenest(intervals: tuple[Interval, ...]) -> Interval | None:
    """The interval with the highest share; max() keeps the earliest of equals."""
    return max(intervals, key=lambda item: item.share, default=None)


def _has_values(
    coordinator: EcsCoordinator, description: EcsSourceSensorDescription
) -> bool:
    sources = coordinator.data.sources
    offshore = _has_offshore(sources)
    return any(description.value_fn(item, offshore) is not None for item in sources)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EcsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the sensors of one country."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        [
            EcsShareSensor(coordinator),
            EcsSignalSensor(coordinator),
            EcsGreenestSensor(coordinator, "greenest_today", end_of_today),
            EcsGreenestSensor(coordinator, "greenest_24h", end_of_next_24h),
            EcsNextGreenSensor(coordinator),
            EcsGreenestWindowSensor(coordinator),
            EcsForecastEndSensor(coordinator),
        ]
    )
    registry = er.async_get(hass)
    if coordinator.price_zone is not None:
        async_add_entities(
            [
                EcsPriceSensor(coordinator),
                EcsCheapestSensor(coordinator, "cheapest_today", end_of_today),
                EcsCheapestSensor(coordinator, "cheapest_24h", end_of_next_24h),
            ]
        )
    else:
        # Turned off in the options: drop the price sensors instead of
        # leaving them behind as "no longer provided".
        for key in PRICE_KEYS:
            entity_id = registry.async_get_entity_id(
                "sensor", DOMAIN, f"{coordinator.country}_{key}"
            )
            if entity_id is not None:
                registry.async_remove(entity_id)
    # A solar or wind sensor only for a series the country has: the API
    # sends null for the others (no solar share for Norway, no offshore
    # wind for most). The shares can also be missing at setup, their
    # endpoint fails more often, so a sensor is added once its values
    # arrive. One registered before is added right away, so it does not
    # linger as "not provided".
    pending: list[EcsSourceSensorDescription] = []
    known: list[EcsSourceSensorDescription] = []
    for description in SOURCE_SENSORS:
        registered = registry.async_get_entity_id(
            "sensor", DOMAIN, f"{coordinator.country}_{description.key}"
        )
        if registered is not None or _has_values(coordinator, description):
            known.append(description)
        else:
            pending.append(description)
    async_add_entities(
        EcsSourceSensor(coordinator, description) for description in known
    )
    if not pending:
        return

    listening: list[Callable[[], None]] = []

    @callback
    def _async_stop_listening() -> None:
        while listening:
            listening.pop()()

    @callback
    def _async_add_arrived() -> None:
        arrived = [
            description
            for description in pending
            if _has_values(coordinator, description)
        ]
        for description in arrived:
            pending.remove(description)
            _LOGGER.debug(
                "%s: Values for %s arrived, adding the sensor",
                coordinator.country,
                description.key,
            )
        if not pending:
            _async_stop_listening()
        if arrived:
            async_add_entities(
                EcsSourceSensor(coordinator, description) for description in arrived
            )

    listening.append(coordinator.async_add_listener(_async_add_arrived))
    entry.async_on_unload(_async_stop_listening)


class EcsShareSensor(EcsEntity, SensorEntity):
    """Renewable share of the load in the current interval, with the forecast."""

    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 1
    # The forecast is up to three days in 15-minute steps, too big for the
    # database. generated_at changes with every fetch, and forecast_end is
    # already recorded by the "Forecast until" sensor.
    _unrecorded_attributes = frozenset({"forecast", "forecast_end", "generated_at"})

    def __init__(self, coordinator: EcsCoordinator) -> None:
        """Set up the share sensor."""
        super().__init__(coordinator, "share")

    @property
    def native_value(self) -> float | None:
        """The share of the current interval (can be above 100 %)."""
        item = self.current_interval
        return None if item is None else item.share

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """The forecast from the current interval on, and its state."""
        data = self.coordinator.data
        first = data.intervals[0] if data.intervals else None
        return {
            "forecast": [
                {
                    "start": local_iso(item.start),
                    "share": item.share,
                    "signal": _signal_state(item.signal),
                }
                for item in data.intervals_from(dt_util.utcnow())
            ],
            # The dashboard cards need both to draw where the forecast stops
            # and how wide a bar is (15 or 60 minutes, by country).
            "forecast_end": None
            if data.forecast_end is None
            else local_iso(data.forecast_end),
            "interval_minutes": None
            if first is None
            else round((first.end - first.start).total_seconds() / 60),
            "generated_at": None
            if data.generated_at is None
            else local_iso(data.generated_at),
            "substitute": data.substitute,
        }


class EcsSignalSensor(EcsEntity, SensorEntity):
    """The traffic signal of the current interval."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = list(SIGNAL_STATES.values())

    def __init__(self, coordinator: EcsCoordinator) -> None:
        """Set up the signal sensor."""
        super().__init__(coordinator, "signal")

    @property
    def native_value(self) -> str | None:
        """green, yellow, red or grid_congestion."""
        item = self.current_interval
        return None if item is None else _signal_state(item.signal)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """The code as the API sends it (-1 to 2)."""
        item = self.current_interval
        return {"code": None if item is None else item.signal}


class EcsGreenestSensor(EcsEntity, SensorEntity):
    """Start of the interval with the highest share in a time window.

    Only intervals that have not started yet count, so the value always lies
    ahead and a time trigger on it can still fire; "Greenest now" tells
    whether the current interval is as green as it gets. The window ends at
    the end of the forecast at the latest: ``window_complete`` says whether
    the forecast covers all of it.
    """

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(
        self,
        coordinator: EcsCoordinator,
        key: str,
        window_end: Callable[[datetime], datetime],
    ) -> None:
        """Set up the sensor ``key`` for the window up to ``window_end``."""
        super().__init__(coordinator, key)
        self._window_end = window_end

    def _best(self) -> Interval | None:
        now = dt_util.utcnow()
        return _greenest(
            self.coordinator.data.intervals_ahead(now, self._window_end(now))
        )

    @property
    def native_value(self) -> datetime | None:
        """Start of the greenest interval; unknown when none is left."""
        best = self._best()
        return None if best is None else best.start

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Share, signal and end of the greenest interval, and the window."""
        now = dt_util.utcnow()
        window_end = self._window_end(now)
        forecast_end = self.coordinator.data.forecast_end
        best = self._best()
        return {
            "share": None if best is None else best.share,
            "signal": None if best is None else _signal_state(best.signal),
            "end": None if best is None else local_iso(best.end),
            "window_end": local_iso(window_end),
            "window_complete": forecast_end is not None and forecast_end >= window_end,
        }


class EcsNextGreenSensor(EcsEntity, SensorEntity):
    """Start of the next green phase that has not started yet.

    While the signal is green, this is the phase after the current one;
    "Green now" with its ``until`` attribute covers the current phase.
    """

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator: EcsCoordinator) -> None:
        """Set up the sensor."""
        super().__init__(coordinator, "next_green")

    def _next_phase(self) -> tuple[Interval, datetime] | None:
        now = dt_util.utcnow()
        intervals = self.coordinator.data.intervals_from(now)
        for index, item in enumerate(intervals):
            if item.start <= now or item.signal != SIGNAL_GREEN:
                continue
            before = intervals[index - 1] if index else None
            # A green interval right after a green one continues that phase.
            if (
                before is None
                or before.signal != SIGNAL_GREEN
                or before.end != item.start
            ):
                return item, green_run_end(intervals, index)
        return None

    @property
    def native_value(self) -> datetime | None:
        """Start of the next green phase; unknown when the forecast has none."""
        phase = self._next_phase()
        return None if phase is None else phase[0].start

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """End and length of that phase."""
        phase = self._next_phase()
        if phase is None:
            return {"end": None, "duration_minutes": None}
        start, end = phase[0].start, phase[1]
        return {
            "end": local_iso(end),
            "duration_minutes": round((end - start).total_seconds() / 60),
        }


class EcsGreenestWindowSensor(EcsEntity, SensorEntity):
    """Start of the greenest window of the length set in the options.

    For appliances that run for hours: the stretch with the highest average
    share, starting within the next 24 hours. Once it has started it stays
    until its end, so the state can lie in the past while it runs; "In
    greenest window" tells whether it is running.
    """

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator: EcsCoordinator) -> None:
        """Set up the sensor."""
        super().__init__(coordinator, "greenest_window")

    @property
    def native_value(self) -> datetime | None:
        """Start of the window; unknown when the forecast is too short."""
        window = self.coordinator.greenest_window(dt_util.utcnow())
        return None if window is None else window.start

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """End, average share and length of the window."""
        window = self.coordinator.greenest_window(dt_util.utcnow())
        return {
            "end": None if window is None else local_iso(window.end),
            "share": None if window is None else window.share,
            "duration_minutes": round(
                self.coordinator.window_duration.total_seconds() / 60
            ),
        }


def _per_kwh(item: PriceInterval) -> float:
    """The price per MWh from the API per kWh, the unit of household tariffs."""
    return round(item.price / 1000, 5)


def price_attribution(license_text: str | None) -> str:
    """Credit line of the prices: their licence differs by bidding zone."""
    base = "Data: energy-charts.info (Fraunhofer ISE)"
    if license_text is None:
        return base
    if license_text.startswith("CC BY 4.0"):
        if "SMARD" in license_text:
            return f"{base}, Bundesnetzagentur | SMARD.de, CC BY 4.0"
        return f"{base}, CC BY 4.0"
    return f"{base}, for private and internal use only"


class EcsPriceEntity(EcsEntity):
    """An entity of the day-ahead price.

    It does not depend on the signal forecast: when Energy-Charts skips the
    next day of the signal, the prices can still be there.
    """

    @property
    def attribution(self) -> str:
        """The credit line with the licence of the zone's prices."""
        return price_attribution(self.coordinator.data.price_license)

    @property
    def available(self) -> bool:
        """Available while updates work, whether or not the signal covers now."""
        return self.coordinator.last_update_success


class EcsPriceSensor(EcsPriceEntity, SensorEntity):
    """Day-ahead spot market price of the current interval, with the forecast.

    The wholesale price of the bidding zone, without taxes, grid fees or
    supplier margins: good for comparing hours, not the price on the bill.
    """

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 3
    _unrecorded_attributes = frozenset({"forecast", "license"})

    def __init__(self, coordinator: EcsCoordinator) -> None:
        """Set up the price sensor."""
        super().__init__(coordinator, "price")

    def _current(self) -> PriceInterval | None:
        return self.coordinator.data.price_at(dt_util.utcnow())

    @property
    def native_unit_of_measurement(self) -> str:
        """EUR/kWh, or the currency the zone is priced in (UAH for Ukraine)."""
        return f"{self.coordinator.data.price_currency or 'EUR'}/kWh"

    @property
    def available(self) -> bool:
        """Unavailable when no price covers the current interval."""
        return super().available and self._current() is not None

    @property
    def native_value(self) -> float | None:
        """The price of the current interval in EUR/kWh."""
        item = self._current()
        return None if item is None else _per_kwh(item)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """The prices from now on, the bidding zone and its licence."""
        data = self.coordinator.data
        return {
            "forecast": [
                {"start": local_iso(item.start), "price": _per_kwh(item)}
                for item in data.prices_from(dt_util.utcnow())
            ],
            "zone": data.price_zone,
            "license": data.price_license,
        }


class EcsCheapestSensor(EcsPriceEntity, SensorEntity):
    """Start of the interval with the lowest price in a time window.

    Like the greenest time sensors: only intervals that have not started yet
    count, and the window ends where the known prices end.
    """

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(
        self,
        coordinator: EcsCoordinator,
        key: str,
        window_end: Callable[[datetime], datetime],
    ) -> None:
        """Set up the sensor ``key`` for the window up to ``window_end``."""
        super().__init__(coordinator, key)
        self._window_end = window_end

    def _cheapest(self) -> PriceInterval | None:
        now = dt_util.utcnow()
        end = self._window_end(now)
        ahead = [
            item for item in self.coordinator.data.prices if now < item.start < end
        ]
        # min() keeps the earliest of equal prices.
        return min(ahead, key=lambda item: item.price, default=None)

    @property
    def native_value(self) -> datetime | None:
        """Start of the cheapest interval; unknown when none is left."""
        item = self._cheapest()
        return None if item is None else item.start

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Price and end of that interval, and the window."""
        now = dt_util.utcnow()
        window_end = self._window_end(now)
        prices_end = self.coordinator.data.prices_end
        item = self._cheapest()
        return {
            "price": None if item is None else _per_kwh(item),
            "end": None if item is None else local_iso(item.end),
            "window_end": local_iso(window_end),
            "window_complete": prices_end is not None and prices_end >= window_end,
        }


class EcsForecastEndSensor(EcsEntity, SensorEntity):
    """End of the forecast; it reaches the next day only from the evening on."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    # Few users need it; the same time is the attribute window_end's limit.
    _attr_entity_registry_enabled_default = False
    # It changes with every fetch, while the state rarely does.
    _unrecorded_attributes = frozenset({"generated_at"})

    def __init__(self, coordinator: EcsCoordinator) -> None:
        """Set up the sensor."""
        super().__init__(coordinator, "forecast_end")

    @property
    def native_value(self) -> datetime | None:
        """End of the last interval of the forecast."""
        return self.coordinator.data.forecast_end

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """When Energy-Charts made the forecast."""
        generated = self.coordinator.data.generated_at
        return {"generated_at": None if generated is None else local_iso(generated)}


class EcsSourceSensor(EcsEntity, SensorEntity):
    """Share of solar, wind or other renewables now, with the forecast."""

    entity_description: EcsSourceSensorDescription
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 1
    _unrecorded_attributes = frozenset({"forecast"})

    def __init__(
        self, coordinator: EcsCoordinator, description: EcsSourceSensorDescription
    ) -> None:
        """Set up the sensor for ``description``."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    def _current(self) -> float | None:
        data = self.coordinator.data
        item = data.source_at(dt_util.utcnow())
        if item is None:
            return None
        return self.entity_description.value_fn(item, _has_offshore(data.sources))

    @property
    def available(self) -> bool:
        """Unavailable when the shares do not cover the current interval."""
        return super().available and self._current() is not None

    @property
    def native_value(self) -> float | None:
        """The share of the current interval."""
        return self._current()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """The forecast of this share from the current interval on."""
        value_fn = self.entity_description.value_fn
        data = self.coordinator.data
        offshore = _has_offshore(data.sources)
        return {
            "forecast": [
                {"start": local_iso(item.start), "share": value_fn(item, offshore)}
                for item in data.sources_from(dt_util.utcnow())
            ]
        }

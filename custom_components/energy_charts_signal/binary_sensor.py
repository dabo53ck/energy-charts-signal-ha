"""Binary sensors: is the signal green, is now the greenest time?"""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .api import SIGNAL_GREEN
from .coordinator import EcsConfigEntry, EcsCoordinator
from .entity import EcsEntity, end_of_next_24h, green_run_end, local_iso

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EcsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the binary sensors of one country."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        [
            EcsGreenNowSensor(coordinator),
            EcsGreenestNowSensor(coordinator),
            EcsInGreenestWindowSensor(coordinator),
            EcsApiConnectionSensor(coordinator),
        ]
    )


class EcsGreenNowSensor(EcsEntity, BinarySensorEntity):
    """On while the traffic signal is green.

    Green means a high share compared with what is usual for the country
    in this month, so the same share can be green in one country and red in
    another. For an own threshold, use a threshold helper on the share.
    """

    def __init__(self, coordinator: EcsCoordinator) -> None:
        """Set up the binary sensor."""
        super().__init__(coordinator, "green_now")

    @property
    def is_on(self) -> bool | None:
        """True while the signal is green; unknown when it is missing."""
        item = self.current_interval
        if item is None or item.signal is None:
            return None
        return item.signal == SIGNAL_GREEN

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Until when it stays green, as far as the forecast knows."""
        if not self.is_on:
            return {"until": None}
        intervals = self.coordinator.data.intervals_from(dt_util.utcnow())
        return {"until": local_iso(green_run_end(intervals, 0))}


class EcsGreenestNowSensor(EcsEntity, BinarySensorEntity):
    """On while no interval of the next 24 hours has a higher share.

    The answer to "start now or wait?". Unknown at the end of the forecast,
    with nothing left to compare.
    """

    def __init__(self, coordinator: EcsCoordinator) -> None:
        """Set up the binary sensor."""
        super().__init__(coordinator, "greenest_now")

    def _best_ahead(self) -> float | None:
        now = dt_util.utcnow()
        intervals = self.coordinator.data.intervals_ahead(now, end_of_next_24h(now))
        return max((item.share for item in intervals), default=None)

    @property
    def is_on(self) -> bool | None:
        """True when the share now is at least the best of the next 24 hours."""
        item, best = self.current_interval, self._best_ahead()
        return None if item is None or best is None else item.share >= best

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Share now and the best share of the next 24 hours."""
        item = self.current_interval
        return {
            "share": None if item is None else item.share,
            "best_share_24h": self._best_ahead(),
        }


class EcsInGreenestWindowSensor(EcsEntity, BinarySensorEntity):
    """On while the greenest window of the set length is running.

    The trigger for appliances that run for hours: it turns on at the start
    of the window the sensor "Greenest window" shows. Unknown while the
    forecast is too short for a window.
    """

    def __init__(self, coordinator: EcsCoordinator) -> None:
        """Set up the binary sensor."""
        super().__init__(coordinator, "in_greenest_window")

    @property
    def is_on(self) -> bool | None:
        """True from the start to the end of the window."""
        now = dt_util.utcnow()
        window = self.coordinator.greenest_window(now)
        return None if window is None else window.contains(now)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Until when the running window lasts."""
        now = dt_util.utcnow()
        window = self.coordinator.greenest_window(now)
        if window is None or not window.contains(now):
            return {"until": None}
        return {"until": local_iso(window.end)}


class EcsApiConnectionSensor(EcsEntity, BinarySensorEntity):
    """Off while Energy-Charts does not answer or answers with HTTP 5xx.

    Shows at a glance that a failing update is an outage at Energy-Charts.
    It stays available when the kept forecast is over and the other
    entities go unavailable.
    """

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: EcsCoordinator) -> None:
        """Set up the binary sensor."""
        super().__init__(coordinator, "api_connection")

    @property
    def available(self) -> bool:
        """Available once the API was asked."""
        return self.coordinator.api_reachable is not None

    @property
    def is_on(self) -> bool | None:
        """True while the last request to Energy-Charts got an answer."""
        return self.coordinator.api_reachable

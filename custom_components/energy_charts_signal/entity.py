"""Base entity and time windows for the Energy-Charts Signal integration."""

from __future__ import annotations

from datetime import datetime, timedelta

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .api import SIGNAL_GREEN, Interval
from .const import ATTRIBUTION, DOMAIN, WEBSITE_URL
from .coordinator import EcsCoordinator


def end_of_today(now: datetime) -> datetime:
    """Next local midnight."""
    return dt_util.start_of_local_day(dt_util.as_local(now).date() + timedelta(days=1))


def end_of_next_24h(now: datetime) -> datetime:
    """24 hours after the start of the current quarter hour.

    Counted from the quarter hour, not from the second: the end then stays
    the same between two changes of the values, and reads as a clock time.
    """
    start = now.replace(minute=now.minute - now.minute % 15, second=0, microsecond=0)
    return dt_util.as_local(start + timedelta(hours=24))


def local_iso(value: datetime) -> str:
    """A time for an attribute: ISO 8601 in Home Assistant's time zone."""
    return dt_util.as_local(value).isoformat()


def green_run_end(intervals: tuple[Interval, ...], first: int) -> datetime:
    """End of the unbroken run of green intervals that starts at ``first``."""
    end = intervals[first].end
    for item in intervals[first + 1 :]:
        if item.signal != SIGNAL_GREEN or item.start != end:
            break
        end = item.end
    return end


class EcsEntity(CoordinatorEntity[EcsCoordinator]):
    """An entity of one country; all of them share one service device."""

    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION

    def __init__(self, coordinator: EcsCoordinator, key: str) -> None:
        """Set up the entity ``key`` of the coordinator's country."""
        super().__init__(coordinator)
        country = coordinator.country
        self._attr_translation_key = key
        self._attr_unique_id = f"{country}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, country)},
            name=coordinator.config_entry.title,
            manufacturer="Fraunhofer ISE",
            model="Energy-Charts",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=WEBSITE_URL,
        )

    @property
    def current_interval(self) -> Interval | None:
        """The interval that is running now."""
        return self.coordinator.data.interval_at(dt_util.utcnow())

    @property
    def available(self) -> bool:
        """Unavailable when the forecast does not cover the current interval."""
        return super().available and self.current_interval is not None

"""The action that finds the greenest window of a chosen length."""

from __future__ import annotations

from datetime import datetime, timedelta

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.util import dt as dt_util

from .const import DOMAIN, SERVICE_FIND_GREENEST_WINDOW, WINDOW_STEP
from .coordinator import EcsConfigEntry
from .entity import local_iso
from .window import best_window

try:
    import probatio as vol
except ImportError:  # pragma: no cover - Home Assistant before 2026.9
    import voluptuous as vol  # type: ignore[no-redef]

ATTR_CONFIG_ENTRY_ID = "config_entry_id"
ATTR_DURATION = "duration"
ATTR_START_AFTER = "start_after"
ATTR_END_BEFORE = "end_before"

# Longer than any forecast the API sends ahead of the current day.
MAX_ACTION_DURATION = timedelta(hours=24)

SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Required(ATTR_DURATION): cv.time_period,
        vol.Optional(ATTR_START_AFTER): cv.datetime,
        vol.Optional(ATTR_END_BEFORE): cv.datetime,
    }
)


def _aware(value: datetime | None) -> datetime | None:
    """A time without a zone is meant in Home Assistant's time zone."""
    if value is None or value.tzinfo is not None:
        return value
    return value.replace(tzinfo=dt_util.get_default_time_zone())


def _entry(hass: HomeAssistant, entry_id: str) -> EcsConfigEntry:
    entry: EcsConfigEntry | None = hass.config_entries.async_get_entry(entry_id)
    if entry is None or entry.domain != DOMAIN:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="entry_not_found",
            translation_placeholders={"entry_id": entry_id},
        )
    if entry.state is not ConfigEntryState.LOADED:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="entry_not_loaded",
            translation_placeholders={"entry": entry.title},
        )
    return entry


async def _async_find_greenest_window(call: ServiceCall) -> ServiceResponse:
    """Answer with the window of the given length with the highest share."""
    entry = _entry(call.hass, call.data[ATTR_CONFIG_ENTRY_ID])
    duration: timedelta = call.data[ATTR_DURATION]
    if not WINDOW_STEP <= duration <= MAX_ACTION_DURATION:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="invalid_duration"
        )
    start_after = _aware(call.data.get(ATTR_START_AFTER))
    end_before = _aware(call.data.get(ATTR_END_BEFORE))
    # In UTC: across a change of the clocks the wall times would be wrong.
    if (
        start_after is not None
        and end_before is not None
        and dt_util.as_utc(end_before) - dt_util.as_utc(start_after) < duration
    ):
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="invalid_range"
        )
    data = entry.runtime_data.coordinator.data
    # Windows start at an interval from now on, like the sensor's; an
    # earlier start_after changes nothing, the past cannot be planned.
    first_start = dt_util.utcnow()
    if start_after is not None and start_after > first_start:
        first_start = start_after
    window = best_window(
        data.intervals,
        first_start=first_start,
        duration=duration,
        end_before=end_before,
    )
    return {
        "start": None if window is None else local_iso(window.start),
        "end": None if window is None else local_iso(window.end),
        "share": None if window is None else window.share,
        "duration_minutes": round(duration.total_seconds() / 60),
        "forecast_end": None
        if data.forecast_end is None
        else local_iso(data.forecast_end),
    }


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the actions of the integration."""
    hass.services.async_register(
        DOMAIN,
        SERVICE_FIND_GREENEST_WINDOW,
        _async_find_greenest_window,
        schema=SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )

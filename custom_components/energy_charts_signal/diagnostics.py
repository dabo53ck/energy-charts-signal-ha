"""Diagnostics for the Energy-Charts Signal integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .const import CONF_POSTAL_CODE
from .coordinator import EcsConfigEntry

# The postal code tells where the user lives.
TO_REDACT = {CONF_POSTAL_CODE}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: EcsConfigEntry
) -> dict[str, Any]:
    """Settings (redacted) and a summary of the kept forecast."""
    coordinator = entry.runtime_data.coordinator
    data = coordinator.data
    now = dt_util.utcnow()
    current = data.interval_at(now)
    source = data.source_at(now)
    return {
        "entry": {
            "data": dict(entry.data),
            "options": async_redact_data(dict(entry.options), TO_REDACT),
        },
        "last_update_success": coordinator.last_update_success,
        "using_previous_forecast": coordinator.using_previous_forecast,
        "api_reachable": coordinator.api_reachable,
        "forecast": {
            "generated_at": None
            if data.generated_at is None
            else data.generated_at.isoformat(),
            "substitute": data.substitute,
            "intervals": len(data.intervals),
            "first_start": data.intervals[0].start.isoformat()
            if data.intervals
            else None,
            "end": None if data.forecast_end is None else data.forecast_end.isoformat(),
            "current": None
            if current is None
            else {
                "start": current.start.isoformat(),
                "end": current.end.isoformat(),
                "share": current.share,
                "signal": current.signal,
            },
        },
        "prices": {
            "zone": coordinator.price_zone,
            "intervals": len(data.prices),
            "currency": data.price_currency,
            "last_fetch_failed": data.prices_failed,
            "end": None if data.prices_end is None else data.prices_end.isoformat(),
            "license": data.price_license,
        },
        "sources": {
            "intervals": len(data.sources),
            "last_fetch_failed": data.sources_failed,
            "end": data.sources[-1].end.isoformat() if data.sources else None,
            "current": None
            if source is None
            else {
                "solar": source.solar,
                "wind_onshore": source.wind_onshore,
                "wind_offshore": source.wind_offshore,
                "renewable": source.renewable,
            },
        },
    }

"""The Energy-Charts Signal integration (renewable share and traffic signal)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType

from .api import EcsClient
from .const import DOMAIN
from .coordinator import (
    ISSUE_PRICE_DEPRECATED,
    ISSUE_SIGNAL_DEPRECATED,
    ISSUE_SOURCES_DEPRECATED,
    STORAGE_VERSION,
    EcsConfigEntry,
    EcsCoordinator,
    EcsRuntimeData,
    price_in_use,
    storage_key,
)
from .frontend import async_register_cards
from .services import async_setup_services

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the dashboard cards and register the actions, once for all entries."""
    await async_register_cards(hass)
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: EcsConfigEntry) -> bool:
    """Set up one country from a config entry."""
    coordinator = EcsCoordinator(hass, entry, EcsClient(async_get_clientsession(hass)))
    await coordinator.async_load_stored_forecast()
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = EcsRuntimeData(coordinator=coordinator)

    @callback
    def _async_new_interval(now: datetime) -> None:
        # The values of the current interval come from the kept forecast:
        # move on at every quarter hour, between the fetches.
        coordinator.async_update_listeners()

    # One second past the quarter: a time trigger on a greenest-time sensor
    # fires at hh:mm:00 first, before the sensor moves on to a later time
    # (a state change would cancel the pending trigger).
    entry.async_on_unload(
        async_track_time_change(hass, _async_new_interval, minute="/15", second=1)
    )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: EcsConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: EcsConfigEntry) -> None:
    """Delete the stored forecast of a removed entry, and repairs nobody needs."""
    await Store[dict[str, Any]](
        hass, STORAGE_VERSION, storage_key(entry.entry_id)
    ).async_remove()
    if not price_in_use(hass, entry.entry_id):
        ir.async_delete_issue(hass, DOMAIN, ISSUE_PRICE_DEPRECATED)
    if not any(
        other.entry_id != entry.entry_id
        for other in hass.config_entries.async_entries(DOMAIN)
    ):
        for issue_id in (ISSUE_SIGNAL_DEPRECATED, ISSUE_SOURCES_DEPRECATED):
            ir.async_delete_issue(hass, DOMAIN, issue_id)

"""Tests for setting up and unloading an entry, and the quarter-hour refresh."""

from __future__ import annotations

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import MAJOR_VERSION, MINOR_VERSION
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from custom_components.energy_charts_signal.api import SIGNAL_URL
from custom_components.energy_charts_signal.const import DOMAIN

from .conftest import (
    COUNTRY,
    NOW,
    calls,
    entity_id,
    point_at,
    setup_entry,
    signal_answer,
)
from .ha_testing import AiohttpClientMocker, MockConfigEntry, async_fire_time_changed


async def test_setup_and_unload(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """One service device with all entities; unloading works."""
    await setup_entry(hass, mock_config_entry)
    assert mock_config_entry.state is ConfigEntryState.LOADED

    (device,) = dr.async_entries_for_config_entry(
        dr.async_get(hass), mock_config_entry.entry_id
    )
    assert device.identifiers == {(DOMAIN, COUNTRY)}
    assert device.name == "Energy-Charts Germany"
    assert device.manufacturer == "Fraunhofer ISE"
    assert device.entry_type is dr.DeviceEntryType.SERVICE
    entities = er.async_entries_for_config_entry(
        er.async_get(hass), mock_config_entry.entry_id
    )
    assert sorted(entity.unique_id for entity in entities) == sorted(
        f"{COUNTRY}_{key}"
        for key in (
            "share",
            "signal",
            "greenest_today",
            "greenest_24h",
            "next_green",
            "greenest_window",
            "forecast_end",
            "solar_share",
            "wind_share",
            "wind_onshore_share",
            "wind_offshore_share",
            "other_share",
            "green_now",
            "greenest_now",
            "in_greenest_window",
            "api_connection",
        )
    )
    assert all(entity.device_id == device.id for entity in entities)

    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    assert mock_config_entry.state is ConfigEntryState.NOT_LOADED


async def test_setup_retry_when_api_down(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Without a first forecast the setup is retried later."""
    aioclient_mock.get(SIGNAL_URL, status=503)

    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.SETUP_RETRY
    # The setup message tells that Energy-Charts is down. From 2026.9 on,
    # Home Assistant also keeps the translation key, so the UI shows the
    # message in the user's language; before, it shows the English text.
    assert "Energy-Charts is not available at the moment" in str(
        mock_config_entry.reason
    )
    if (MAJOR_VERSION, MINOR_VERSION) >= (2026, 9):
        assert mock_config_entry.error_reason_translation_key == "server_error"


async def test_values_follow_the_quarter_hour_without_fetching(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """One second past the quarter hour the entities show the next interval."""
    # 12:20 and 12:30 in Germany have different shares in the fixture.
    start = NOW.replace(minute=20)
    frozen.move_to(start)
    await setup_entry(hass, mock_config_entry)
    share = entity_id(hass, "sensor", "share")
    data = signal_answer()
    assert float(hass.states.get(share).state) == point_at(data, start)["share"]

    quarter = NOW.replace(minute=30)
    frozen.move_to(quarter)
    async_fire_time_changed(hass, quarter)
    await hass.async_block_till_done()
    # Still the old value at hh:30:00, so time triggers on it fire first.
    assert float(hass.states.get(share).state) == point_at(data, start)["share"]

    after = quarter + timedelta(seconds=1)
    frozen.move_to(after)
    async_fire_time_changed(hass, after)
    await hass.async_block_till_done()
    new = float(hass.states.get(share).state)
    assert new == point_at(data, after)["share"]
    assert new != point_at(data, start)["share"]
    assert len(calls(mock_api, SIGNAL_URL)) == 1


async def test_remove_entry_deletes_the_stored_forecast(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    hass_storage: dict[str, object],
) -> None:
    """Removing the entry removes its file in .storage."""
    await setup_entry(hass, mock_config_entry)
    frozen.tick(timedelta(seconds=11))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    key = f"{DOMAIN}.{mock_config_entry.entry_id}"
    assert key in hass_storage

    assert await hass.config_entries.async_remove(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert key not in hass_storage

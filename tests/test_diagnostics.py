"""Tests for the diagnostics download."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.components.diagnostics import get_diagnostics_for_config_entry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker
from pytest_homeassistant.typing import ClientSessionGenerator

from custom_components.energy_charts_signal.const import CONF_POSTAL_CODE
from custom_components.energy_charts_signal.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .conftest import mock_country, setup_entry, signal_answer


async def test_diagnostics_redacts_the_postal_code(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    hass_client: ClientSessionGenerator,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The postal code never appears; the summary does."""
    mock_config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        mock_config_entry, options={CONF_POSTAL_CODE: "10117"}
    )
    await setup_entry(hass, mock_config_entry)

    result = await get_diagnostics_for_config_entry(
        hass, hass_client, mock_config_entry
    )
    assert "10117" not in json.dumps(result)
    assert result["entry"] == {
        "data": {"country": "de"},
        "options": {CONF_POSTAL_CODE: "**REDACTED**"},
    }
    assert result["last_update_success"] is True
    assert result["using_previous_forecast"] is False
    assert result["api_reachable"] is True
    forecast = result["forecast"]
    assert forecast["generated_at"] == signal_answer()["generated_at"]
    assert forecast["intervals"] == 96
    assert forecast["first_start"] == "2026-12-02T23:00:00+00:00"
    assert forecast["end"] == "2026-12-03T23:00:00+00:00"
    assert forecast["current"]["start"] == "2026-12-03T11:00:00+00:00"
    sources = result["sources"]
    assert sources["last_fetch_failed"] is False
    assert sources["current"]["solar"] is not None
    assert sources["current"]["renewable"] is not None


async def test_diagnostics_without_current_values(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """After the end of the forecast and without shares: nulls, no error."""
    data = signal_answer()
    del data["generated_at"]
    mock_country(aioclient_mock, signal=data, sources_status=500)
    await setup_entry(hass, mock_config_entry)
    frozen.move_to(datetime(2026, 12, 4, 0, 0, tzinfo=UTC))

    # Called directly: the access token of hass_client has expired by now.
    result = await async_get_config_entry_diagnostics(hass, mock_config_entry)
    assert result["forecast"]["current"] is None
    assert result["forecast"]["generated_at"] is None
    assert result["sources"] == {
        "intervals": 0,
        "last_fetch_failed": True,
        "end": None,
        "current": None,
    }

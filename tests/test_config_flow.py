"""Tests for the config flow and the options flow."""

from __future__ import annotations

import logging
from typing import Any

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.energy_charts_signal.api import SIGNAL_URL
from custom_components.energy_charts_signal.const import (
    CONF_COUNTRY,
    CONF_POSTAL_CODE,
    CONF_WINDOW_DURATION,
    DOMAIN,
)

from .conftest import calls, mock_country, setup_entry, signal_answer


async def _start(hass: HomeAssistant) -> dict[str, Any]:
    result: dict[str, Any] = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    return result


def _suggested(result: dict[str, Any], key: str) -> Any:
    for field in result["data_schema"].schema:
        if field == key:
            return (field.description or {}).get("suggested_value")
    raise AssertionError(key)


@pytest.mark.parametrize(
    ("ha_country", "expected"), [("DE", "de"), ("GB", "uk"), ("US", None), (None, None)]
)
async def test_country_of_the_instance_is_suggested(
    hass: HomeAssistant, ha_country: str | None, expected: str | None
) -> None:
    """The form starts with Home Assistant's country, if the API has it."""
    hass.config.country = ha_country
    result = await _start(hass)
    assert result["type"] is FlowResultType.FORM
    assert _suggested(result, CONF_COUNTRY) == expected


async def test_create_entry_with_postal_code(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """A country with data becomes an entry; the postal code is an option."""
    mock_country(aioclient_mock)
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_COUNTRY: "de", CONF_POSTAL_CODE: " 10117 "}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Energy-Charts Germany"
    assert result["data"] == {CONF_COUNTRY: "de"}
    assert result["options"] == {CONF_POSTAL_CODE: "10117"}
    assert result["result"].unique_id == "de"
    # The test request; the second one comes from setting up the new entry.
    assert str(calls(aioclient_mock, SIGNAL_URL)[0][1]).endswith("postal_code=10117")


async def test_create_entry_without_postal_code(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Without a postal code the options stay empty."""
    mock_country(aioclient_mock, signal=signal_answer("be"))
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_COUNTRY: "be"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Energy-Charts Belgium"
    assert result["options"] == {}


@pytest.mark.parametrize(
    ("language", "title"),
    [
        ("de", "Energy-Charts Deutschland"),
        ("en", "Energy-Charts Germany"),
        ("fr", "Energy-Charts Allemagne"),
        # No translation of the integration: the English name.
        ("sv", "Energy-Charts Germany"),
    ],
)
async def test_title_in_the_language_of_home_assistant(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
    language: str,
    title: str,
) -> None:
    """The entry is named with the country in Home Assistant's language."""
    hass.config.language = language
    mock_country(aioclient_mock)
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_COUNTRY: "de"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == title


def _ended_before_now() -> dict[str, Any]:
    """An answer like Slovenia's: values up to an hour ago, none for now."""
    data = signal_answer()
    # 12:00 local, the interval running at NOW, is interval 48.
    data["data"] = data["data"][:48]
    return data


@pytest.mark.parametrize(
    ("mock", "errors"),
    [
        ({"json": signal_answer("uk")}, {CONF_COUNTRY: "no_data"}),
        ({"json": _ended_before_now()}, {CONF_COUNTRY: "no_data"}),
        ({"status": 500}, {"base": "cannot_connect"}),
        ({"status": 429}, {"base": "cannot_connect"}),
        ({"json": {"unexpected": True}}, {"base": "unknown"}),
    ],
)
async def test_errors_then_recover(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
    caplog: pytest.LogCaptureFixture,
    mock: dict[str, Any],
    errors: dict[str, str],
) -> None:
    """Problems show on the form; a second try can succeed."""
    caplog.set_level(logging.DEBUG)
    aioclient_mock.get(SIGNAL_URL, **mock)
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_COUNTRY: "uk"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == errors
    assert _suggested(result, CONF_COUNTRY) == "uk"
    refused = "uk: Setup refused, the API has no data for the current time"
    assert (refused in caplog.text) == (errors == {CONF_COUNTRY: "no_data"})

    mock_country(aioclient_mock)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_COUNTRY: "de"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_invalid_postal_code(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """A postal code with odd characters is refused without asking the API."""
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_COUNTRY: "de", CONF_POSTAL_CODE: "10117; DROP"}
    )
    assert result["errors"] == {CONF_POSTAL_CODE: "invalid_postal_code"}
    assert not aioclient_mock.mock_calls


async def test_country_already_configured(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Each country can be set up once."""
    mock_config_entry.add_to_hass(hass)
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_COUNTRY: "de"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


TWO_HOURS = {"hours": 2, "minutes": 0, "seconds": 0}


async def test_options_set_change_and_remove_postal_code(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The postal code can be added, rejected when odd, and removed."""
    await setup_entry(hass, mock_config_entry)

    result = await hass.config_entries.options.async_init(mock_config_entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_POSTAL_CODE: "!", CONF_WINDOW_DURATION: TWO_HOURS}
    )
    assert result["errors"] == {CONF_POSTAL_CODE: "invalid_postal_code"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_POSTAL_CODE: "SW1A  1AA", CONF_WINDOW_DURATION: TWO_HOURS},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert mock_config_entry.options == {
        CONF_POSTAL_CODE: "SW1A 1AA",
        CONF_WINDOW_DURATION: TWO_HOURS,
    }
    await hass.async_block_till_done()

    result = await hass.config_entries.options.async_init(mock_config_entry.entry_id)
    assert _suggested(result, CONF_POSTAL_CODE) == "SW1A 1AA"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_POSTAL_CODE: "  ", CONF_WINDOW_DURATION: TWO_HOURS}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert mock_config_entry.options == {CONF_WINDOW_DURATION: TWO_HOURS}


async def test_options_window_duration(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The window length defaults to 2 hours and takes whole quarter hours."""
    await setup_entry(hass, mock_config_entry)

    result = await hass.config_entries.options.async_init(mock_config_entry.entry_id)
    assert _suggested(result, CONF_WINDOW_DURATION) == TWO_HOURS
    for wrong in (
        {"hours": 0, "minutes": 10, "seconds": 0},
        {"hours": 1, "minutes": 20, "seconds": 0},
        {"hours": 12, "minutes": 15, "seconds": 0},
    ):
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {CONF_WINDOW_DURATION: wrong}
        )
        assert result["errors"] == {CONF_WINDOW_DURATION: "invalid_window_duration"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_WINDOW_DURATION: {"hours": 2, "minutes": 45}}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert mock_config_entry.options == {
        CONF_WINDOW_DURATION: {"hours": 2, "minutes": 45, "seconds": 0}
    }
    await hass.async_block_till_done()
    result = await hass.config_entries.options.async_init(mock_config_entry.entry_id)
    assert _suggested(result, CONF_WINDOW_DURATION) == {
        "hours": 2,
        "minutes": 45,
        "seconds": 0,
    }

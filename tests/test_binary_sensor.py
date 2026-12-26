"""Tests for the binary sensors."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import (
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    EntityCategory,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.energy_charts_signal.api import SIGNAL_URL, parse_signal

from .conftest import (
    NOW,
    entity_id,
    make_entry,
    mock_country,
    point_at,
    set_signals,
    setup_entry,
    signal_answer,
)


def _state(hass: HomeAssistant, key: str, country: str = "de") -> str:
    return hass.states.get(entity_id(hass, "binary_sensor", key, country)).state


def _attrs(hass: HomeAssistant, key: str, country: str = "de") -> dict[str, object]:
    return dict(
        hass.states.get(entity_id(hass, "binary_sensor", key, country)).attributes
    )


async def test_green_now_with_until(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    berlin_time: None,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """On while green; ``until`` is the end of the green run."""
    mock_country(aioclient_mock, signal=signal_answer("gr"), sources_status=500)
    await setup_entry(hass, make_entry("gr", "Energy-Charts Greece"))
    assert _state(hass, "green_now", "gr") == STATE_ON
    assert _attrs(hass, "green_now", "gr")["until"] == "2026-12-03T16:00:00+01:00"


async def test_green_now_off_and_unknown(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Off for red; unknown when the signal is missing."""
    mock_country(aioclient_mock)
    await setup_entry(hass, mock_config_entry)
    assert _state(hass, "green_now") == STATE_OFF
    assert _attrs(hass, "green_now")["until"] is None

    data = set_signals(signal_answer(), "")
    data["data"][48]["values"]["signal"] = None
    mock_country(aioclient_mock, signal=data)
    await mock_config_entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert _state(hass, "green_now") == STATE_UNKNOWN


async def test_greenest_now(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Off when a later interval of the next 24 hours has a higher share."""
    await setup_entry(hass, mock_config_entry)
    forecast = parse_signal(signal_answer())
    best = max(item.share for item in forecast.intervals if item.start > NOW)
    now = point_at(signal_answer(), NOW)["share"]
    assert _state(hass, "greenest_now") == (STATE_ON if now >= best else STATE_OFF)
    attrs = _attrs(hass, "greenest_now")
    assert (attrs["share"], attrs["best_share_24h"]) == (now, best)


async def test_greenest_now_in_the_last_interval(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Unknown when nothing is left to compare; unavailable after the end."""
    frozen.move_to(datetime(2026, 12, 3, 22, 50, tzinfo=UTC))
    await setup_entry(hass, mock_config_entry)
    assert _state(hass, "greenest_now") == STATE_UNKNOWN
    assert _attrs(hass, "greenest_now")["best_share_24h"] is None

    frozen.move_to(datetime(2026, 12, 3, 23, 0, 1, tzinfo=UTC))
    mock_config_entry.runtime_data.coordinator.async_update_listeners()
    await hass.async_block_till_done()
    assert _state(hass, "greenest_now") == STATE_UNAVAILABLE


async def _update_at(
    hass: HomeAssistant, frozen: FrozenDateTimeFactory, when: datetime
) -> None:
    frozen.move_to(when)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def test_api_connection(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Off while Energy-Charts does not answer, also once the forecast is over."""
    await setup_entry(hass, mock_config_entry)
    entry = er.async_get(hass).async_get(
        entity_id(hass, "binary_sensor", "api_connection")
    )
    assert entry is not None
    assert entry.entity_category is EntityCategory.DIAGNOSTIC
    assert entry.disabled_by is None
    assert _attrs(hass, "api_connection")["device_class"] == "connectivity"
    assert _state(hass, "api_connection") == STATE_ON

    mock_api.clear_requests()
    mock_api.get(SIGNAL_URL, status=503)
    await _update_at(hass, frozen, NOW + timedelta(minutes=15))
    assert _state(hass, "api_connection") == STATE_OFF
    assert _state(hass, "green_now") != STATE_UNAVAILABLE

    # The kept forecast is over: the other entities go, this one stays.
    await _update_at(hass, frozen, datetime(2026, 12, 4, 0, 0, tzinfo=UTC))
    assert _state(hass, "green_now") == STATE_UNAVAILABLE
    assert _state(hass, "api_connection") == STATE_OFF

    # Energy-Charts answers again, even if only with the old forecast.
    mock_country(mock_api)
    await _update_at(hass, frozen, datetime(2026, 12, 4, 0, 15, tzinfo=UTC))
    assert _state(hass, "api_connection") == STATE_ON


async def test_api_connection_on_for_other_errors(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """An HTTP error such as 404 is an answer: the API is reachable."""
    await setup_entry(hass, mock_config_entry)
    mock_api.clear_requests()
    mock_api.get(SIGNAL_URL, status=404)
    await _update_at(hass, frozen, NOW + timedelta(minutes=15))
    assert _state(hass, "api_connection") == STATE_ON

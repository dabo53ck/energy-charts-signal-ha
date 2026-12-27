"""Shared fixtures for the Energy-Charts Signal tests."""

from __future__ import annotations

import json
from collections.abc import Generator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from unittest.mock import PropertyMock, patch

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.energy_charts_signal.api import SIGNAL_URL, SOURCES_URL
from custom_components.energy_charts_signal.const import CONF_COUNTRY, DOMAIN

FIXTURES = Path(__file__).parent / "fixtures"

COUNTRY = "de"
ENTRY_ID = "01JENERGYCHARTSSIGNALTEST0"
# 12:05 in Germany, inside the forecasts of the fixtures (2026-12-03).
NOW = datetime(2026, 12, 3, 11, 5, tzinfo=UTC)


def load_fixture(name: str) -> Any:
    """Return a JSON fixture (real API answers, see fixtures/README.md)."""
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def signal_answer(country: str = COUNTRY) -> dict[str, Any]:
    """A fresh copy of the signal answer of ``country``."""
    data: dict[str, Any] = load_fixture(f"signal_{country}.json")
    return data


def sources_answer(country: str = COUNTRY) -> dict[str, Any]:
    """A fresh copy of the solar and wind answer of ``country``."""
    data: dict[str, Any] = load_fixture(f"sources_{country}.json")
    return data


def price_answer() -> dict[str, Any]:
    """A fresh copy of the day-ahead prices of DE-LU (3 and 4 December)."""
    data: dict[str, Any] = load_fixture("price_de.json")
    return data


def set_signals(data: dict[str, Any], signals: str) -> dict[str, Any]:
    """Set the signal codes of a signal answer from a pattern.

    One character per interval from the start: ``X`` grid congestion,
    ``r`` red, ``y`` yellow, ``G`` green, ``.`` keep.
    """
    codes = {"X": -1, "r": 0, "y": 1, "G": 2}
    for point, char in zip(data["data"], signals, strict=False):
        if char != ".":
            point["values"]["signal"] = codes[char]
    return data


@pytest.fixture(autouse=True)
def _auto_enable_custom_integrations(
    enable_custom_integrations: None,
) -> Generator[None]:
    """Enable loading of the custom component in every test."""
    yield


@pytest.fixture
def frozen(freezer: FrozenDateTimeFactory) -> FrozenDateTimeFactory:
    """Freeze the time at NOW, inside the fixture forecasts."""
    freezer.move_to(NOW)
    return freezer


@pytest.fixture
def all_entities_enabled() -> Generator[None]:
    """Also set up the entities that are disabled by default."""
    with patch(
        "homeassistant.helpers.entity.Entity.entity_registry_enabled_default",
        new_callable=PropertyMock(return_value=True),
    ):
        yield


@pytest.fixture
async def berlin_time(hass: HomeAssistant) -> None:
    """Use the time zone of the German fixtures (tests default to US/Pacific)."""
    await hass.config.async_set_time_zone("Europe/Berlin")


def mock_country(
    aioclient_mock: AiohttpClientMocker,
    signal: dict[str, Any] | None = None,
    sources: dict[str, Any] | None = None,
    *,
    sources_status: int = 200,
) -> None:
    """Answer both endpoints (any country) with the given answers."""
    aioclient_mock.clear_requests()
    aioclient_mock.get(SIGNAL_URL, json=signal_answer() if signal is None else signal)
    if sources_status != 200:
        aioclient_mock.get(SOURCES_URL, status=sources_status)
    else:
        aioclient_mock.get(
            SOURCES_URL, json=sources_answer() if sources is None else sources
        )


@pytest.fixture
def mock_api(aioclient_mock: AiohttpClientMocker) -> AiohttpClientMocker:
    """Answer both endpoints with the real German answers."""
    mock_country(aioclient_mock)
    return aioclient_mock


def make_entry(
    country: str = COUNTRY, title: str = "Energy-Charts Germany"
) -> MockConfigEntry:
    """A config entry for ``country``."""
    return MockConfigEntry(
        domain=DOMAIN,
        title=title,
        unique_id=country,
        data={CONF_COUNTRY: country},
        entry_id=ENTRY_ID,
    )


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    """A config entry for Germany."""
    return make_entry()


async def setup_entry(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Add (unless already added) and set up a config entry."""
    if hass.config_entries.async_get_entry(entry.entry_id) is None:
        entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def calls(aioclient_mock: AiohttpClientMocker, url: str) -> list[Any]:
    """The requests made to ``url`` so far, as (method, url) pairs."""
    return [call for call in aioclient_mock.mock_calls if str(call[1]).startswith(url)]


def entity_id(
    hass: HomeAssistant, platform: str, key: str, country: str = COUNTRY
) -> str:
    """Entity ID of the entity ``key`` (looked up by its unique ID)."""
    result = er.async_get(hass).async_get_entity_id(
        platform, DOMAIN, f"{country}_{key}"
    )
    assert result is not None, f"{platform} {key} not registered"
    return result


def point_at(data: dict[str, Any], when: datetime) -> dict[str, Any]:
    """The point of a signal answer whose interval contains ``when``."""
    length = data["interval_minutes"] * 60
    for point in data["data"]:
        start = datetime.fromisoformat(point["timestamp"]).timestamp()
        if start <= when.timestamp() < start + length:
            return dict(point["values"])
    raise AssertionError(f"no point at {when}")

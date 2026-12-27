"""Tests for serving the dashboard cards that come with the integration."""

from __future__ import annotations

import re
from unittest.mock import AsyncMock, MagicMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.energy_charts_signal import frontend

from .conftest import make_entry, setup_entry


async def test_cards_are_served_and_loaded_once(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The card file is served by the integration and loaded on every page."""
    hass.config.components.add("frontend")
    http = MagicMock(async_register_static_paths=AsyncMock())
    with (
        patch.object(hass, "http", http),
        patch.object(frontend, "add_extra_js_url") as add_js,
    ):
        await setup_entry(hass, mock_config_entry)
        # A second call (another entry, a reload) must not register twice:
        # Home Assistant refuses a second route for the same path.
        await frontend.async_register_cards(hass)

    (paths,) = http.async_register_static_paths.await_args.args
    (path,) = paths
    assert path.url_path == "/energy_charts_signal/energy-charts-signal-cards.js"
    assert path.path == str(frontend.CARDS_FILE)
    assert path.cache_headers is True
    assert frontend.CARDS_FILE.is_file()
    # The URL carries a hash of the file, so a new version is not served
    # from the browser cache.
    add_js.assert_called_once()
    (_, url) = add_js.call_args.args
    assert re.fullmatch(
        r"/energy_charts_signal/energy-charts-signal-cards\.js\?v=[0-9a-f]{8}", url
    )
    assert "/static/" not in url


async def test_cards_need_the_frontend(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
) -> None:
    """Without the frontend (no default_config) nothing is registered."""
    with patch.object(frontend, "add_extra_js_url") as add_js:
        await setup_entry(hass, make_entry())
    add_js.assert_not_called()

"""Serve the dashboard cards and badges that come with the integration.

The cards are one JavaScript module next to this file. Home Assistant loads
it on every page (``add_extra_js_url``), so users do not have to add a
dashboard resource. Google Cast loads only dashboard resources; the README
explains how to add one for it.
"""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN

CARDS_FILE = Path(__file__).parent / "frontend" / "energy-charts-signal-cards.js"
# No path segment may be called "static": the service worker of Home
# Assistant caches those for good and ignores the version query.
CARDS_URL = f"/{DOMAIN}/energy-charts-signal-cards.js"
DATA_CARDS_URL: HassKey[str] = HassKey(f"{DOMAIN}_cards_url")


def _file_hash(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()[:8]


async def async_register_cards(hass: HomeAssistant) -> None:
    """Serve the card module and load it on every page, once per run."""
    if DATA_CARDS_URL in hass.data or "frontend" not in hass.config.components:
        return
    version = await hass.async_add_executor_job(_file_hash, CARDS_FILE)
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARDS_URL, str(CARDS_FILE), cache_headers=True)]
    )
    url = f"{CARDS_URL}?v={version}"
    add_extra_js_url(hass, url)
    hass.data[DATA_CARDS_URL] = url

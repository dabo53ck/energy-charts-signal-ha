"""Tests for the Marketplace (HACS) manifest."""

from __future__ import annotations

import json
from pathlib import Path

from homeassistant.generated.countries import COUNTRIES as HA_COUNTRIES

from custom_components.energy_charts_signal.const import (
    COUNTRIES,
    HA_COUNTRY_ALIASES,
)

HACS_JSON = Path(__file__).parents[1] / "hacs.json"


def test_country_matches_the_supported_countries() -> None:
    """The Marketplace lists the integration in exactly the supported countries.

    The Marketplace (HACS) only accepts ISO 3166-1 codes, like Home Assistant
    itself, so Kosovo ("xk") cannot be listed. A new country in const.py
    fails this test until hacs.json lists it too.
    """
    api_to_ha = {api: ha for ha, api in HA_COUNTRY_ALIASES.items()}
    expected = sorted(
        code
        for code in (api_to_ha.get(api, api).upper() for api in COUNTRIES)
        if code in HA_COUNTRIES
    )

    hacs = json.loads(HACS_JSON.read_text(encoding="utf-8"))

    assert hacs.get("country") == expected
    assert "XK" not in expected

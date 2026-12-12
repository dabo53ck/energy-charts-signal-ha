"""Tests for the translation files."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

from custom_components.energy_charts_signal.const import COUNTRIES

COMPONENT = Path(__file__).parents[1] / "custom_components" / "energy_charts_signal"
LANGUAGES = ("de", "en", "es", "fr", "it", "nl", "pl")


def _load(path: Path) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


def _texts(data: dict[str, Any], prefix: str = "") -> dict[str, str]:
    """All texts of a translation file, by their dotted key."""
    result: dict[str, str] = {}
    for key, value in data.items():
        if isinstance(value, dict):
            result.update(_texts(value, f"{prefix}{key}."))
        else:
            result[f"{prefix}{key}"] = value
    return result


def test_languages() -> None:
    """Exactly the languages the README names."""
    files = sorted(path.stem for path in (COMPONENT / "translations").glob("*.json"))
    assert files == list(LANGUAGES)


def test_english_is_the_source() -> None:
    """The English file is a copy of strings.json."""
    assert _load(COMPONENT / "translations" / "en.json") == _load(
        COMPONENT / "strings.json"
    )


@pytest.mark.parametrize("language", LANGUAGES)
def test_translation_is_complete(language: str) -> None:
    """Every language has every text, every country, and nothing else."""
    source = _texts(_load(COMPONENT / "strings.json"))
    texts = _texts(_load(COMPONENT / "translations" / f"{language}.json"))
    assert set(texts) == set(source)
    assert all(isinstance(text, str) and text.strip() for text in texts.values())
    for country in COUNTRIES:
        assert f"selector.country.options.{country}" in texts
    # House style: no long dashes, in any language.
    assert not any(
        dash in text for text in texts.values() for dash in "\u2012\u2013\u2014\u2015"
    )
    # A country name must not be left in English by accident: the names of
    # Germany differ in all seven languages.
    names = {
        _texts(_load(COMPONENT / "translations" / f"{other}.json"))[
            "selector.country.options.de"
        ]
        for other in LANGUAGES
    }
    assert len(names) == len(LANGUAGES)


def test_every_entity_has_an_icon() -> None:
    """Every named entity has an icon; without one, the frontend shows an eye."""
    entities = _load(COMPONENT / "strings.json")["entity"]
    icons = _load(COMPONENT / "icons.json")["entity"]
    for platform, keys in entities.items():
        assert set(keys) == set(icons.get(platform, {})), platform


def test_card_fallback_texts_match_strings() -> None:
    """The cards show their English texts until the translations are loaded."""
    script = (COMPONENT / "frontend" / "energy-charts-signal-cards.js").read_text(
        encoding="utf-8"
    )
    block = re.search(r"const EN = \{(.*?)\n\};", script, re.DOTALL)
    assert block is not None
    fallback = dict(re.findall(r'^\s+(\w+): "([^"]*)",$', block.group(1), re.MULTILINE))
    texts = _load(COMPONENT / "strings.json")["selector"]["card_text"]["options"]
    assert fallback == texts

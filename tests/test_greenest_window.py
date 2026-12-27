"""Tests for the greenest window: sensor, binary sensor and action."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.energy_charts_signal.const import (
    CONF_WINDOW_DURATION,
    DOMAIN,
    SERVICE_FIND_GREENEST_WINDOW,
)

from .conftest import (
    ENTRY_ID,
    entity_id,
    make_entry,
    mock_country,
    setup_entry,
    signal_answer,
)

# Index of the interval 12:00 local in the German fixture (NOW is 12:05).
NOON = 48


def shares(low: float = 20, **ranges: tuple[int, int, float]) -> dict[str, Any]:
    """The German answer with ``low`` from noon on and some higher ranges."""
    data = signal_answer()
    for point in data["data"][NOON:]:
        point["values"]["share"] = low
    for first, last, share in ranges.values():
        for point in data["data"][first:last]:
            point["values"]["share"] = share
    return data


def newer(data: dict[str, Any], minutes: int) -> dict[str, Any]:
    """The answer made ``minutes`` later than the fixture."""
    made = datetime.fromisoformat(data["generated_at"]) + timedelta(minutes=minutes)
    data["generated_at"] = made.isoformat()
    return data


def _sensor(hass: HomeAssistant) -> Any:
    return hass.states.get(entity_id(hass, "sensor", "greenest_window"))


def _binary(hass: HomeAssistant) -> Any:
    return hass.states.get(entity_id(hass, "binary_sensor", "in_greenest_window"))


async def _at(
    hass: HomeAssistant, frozen: FrozenDateTimeFactory, when: datetime
) -> None:
    frozen.move_to(when)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def test_window_ahead(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    berlin_time: None,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """A long green stretch later beats a short peak now."""
    mock_country(
        aioclient_mock,
        signal=shares(peak=(NOON + 4, NOON + 5, 99), plateau=(60, 68, 80)),
    )
    await setup_entry(hass, make_entry())

    sensor = _sensor(hass)
    assert sensor.state == "2026-12-03T14:00:00+00:00"
    assert sensor.attributes["end"] == "2026-12-03T17:00:00+01:00"
    assert sensor.attributes["share"] == 80.0
    assert sensor.attributes["duration_minutes"] == 120
    assert _binary(hass).state == STATE_OFF
    assert _binary(hass).attributes["until"] is None


async def test_running_window_is_kept(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    berlin_time: None,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """A started window stays until its end, even if a better one turns up."""
    mock_country(aioclient_mock, signal=shares(soon=(NOON + 1, NOON + 9, 80)))
    await setup_entry(hass, make_entry())
    # Windows start from now on: the next quarter hour, not 12:00.
    assert _sensor(hass).state == "2026-12-03T11:15:00+00:00"
    assert _binary(hass).state == STATE_OFF

    await _at(hass, frozen, datetime(2026, 12, 3, 11, 15, 1, tzinfo=UTC))
    assert _binary(hass).state == STATE_ON
    assert _binary(hass).attributes["until"] == "2026-12-03T14:15:00+01:00"

    # A newer forecast: a greener stretch from 12:45, and the running
    # window a little less green at its start.
    mock_country(
        aioclient_mock,
        signal=newer(
            shares(soon=(NOON + 1, NOON + 9, 70), later=(NOON + 3, NOON + 11, 95)),
            30,
        ),
    )
    await _at(hass, frozen, datetime(2026, 12, 3, 11, 20, 1, tzinfo=UTC))
    assert _sensor(hass).state == "2026-12-03T11:15:00+00:00"
    # Recomputed from the newer forecast for the same stretch.
    assert _sensor(hass).attributes["share"] == 88.8
    assert _binary(hass).state == STATE_ON

    # Once it has ended, the next window starts at a later boundary, so
    # the binary sensor turns off in between.
    await _at(hass, frozen, datetime(2026, 12, 3, 13, 15, 1, tzinfo=UTC))
    assert _sensor(hass).state == "2026-12-03T13:30:00+00:00"
    assert _sensor(hass).attributes["share"] == 29.4
    assert _binary(hass).state == STATE_OFF
    await _at(hass, frozen, datetime(2026, 12, 3, 13, 30, 1, tzinfo=UTC))
    assert _binary(hass).state == STATE_ON


def be_shares(**hours: float) -> dict[str, Any]:
    """The Belgian (hourly) answer with 20 from noon on and some hours set."""
    data = signal_answer("be")
    for point in data["data"]:
        hour = datetime.fromisoformat(point["timestamp"])
        if hour.day == 3 and hour.hour >= 12:
            point["values"]["share"] = hours.get(f"h{hour.hour}", 20)
    return data


async def test_hourly_country_never_shows_a_past_window(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    berlin_time: None,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """With hourly values a 30-minute window starts at the next full hour."""
    mock_country(aioclient_mock, signal=be_shares(h12=90, h13=85), sources_status=500)
    entry = make_entry("be", "Energy-Charts Belgium")
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        entry, options={CONF_WINDOW_DURATION: {"minutes": 30}}
    )
    await setup_entry(hass, entry)

    def window() -> tuple[str, str]:
        state = hass.states.get(entity_id(hass, "sensor", "greenest_window", "be"))
        on = hass.states.get(
            entity_id(hass, "binary_sensor", "in_greenest_window", "be")
        )
        return state.state, on.state

    # 12:00-12:30 has begun already: the window is 13:00-13:30.
    assert window() == ("2026-12-03T12:00:00+00:00", STATE_OFF)
    await _at(hass, frozen, datetime(2026, 12, 3, 11, 45, 1, tzinfo=UTC))
    assert window() == ("2026-12-03T12:00:00+00:00", STATE_OFF)
    await _at(hass, frozen, datetime(2026, 12, 3, 12, 0, 1, tzinfo=UTC))
    assert window() == ("2026-12-03T12:00:00+00:00", STATE_ON)
    # After its end the next window starts at the next full hour.
    await _at(hass, frozen, datetime(2026, 12, 3, 12, 30, 1, tzinfo=UTC))
    assert window() == ("2026-12-03T13:00:00+00:00", STATE_OFF)


async def test_no_window_at_the_end_of_the_forecast(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Less than the window length left: unknown."""
    frozen.move_to(datetime(2026, 12, 3, 22, 5, tzinfo=UTC))
    await setup_entry(hass, mock_config_entry)
    assert _sensor(hass).state == STATE_UNKNOWN
    assert _sensor(hass).attributes["end"] is None
    assert _sensor(hass).attributes["share"] is None
    assert _binary(hass).state == STATE_UNKNOWN


async def test_length_from_the_options(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    berlin_time: None,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """The window length comes from the entry options."""
    mock_country(aioclient_mock, signal=shares(peak=(NOON + 4, NOON + 6, 90)))
    entry = make_entry()
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        entry, options={CONF_WINDOW_DURATION: {"hours": 0, "minutes": 30}}
    )
    await setup_entry(hass, entry)
    assert _sensor(hass).state == "2026-12-03T12:00:00+00:00"
    assert _sensor(hass).attributes["end"] == "2026-12-03T13:30:00+01:00"
    assert _sensor(hass).attributes["duration_minutes"] == 30


async def test_running_window_survives_a_restart(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    berlin_time: None,
    aioclient_mock: AiohttpClientMocker,
    hass_storage: dict[str, Any],
) -> None:
    """The running window is stored and kept after a restart."""
    mock_country(aioclient_mock, signal=shares(soon=(NOON + 1, NOON + 9, 80)))
    entry = make_entry()
    await setup_entry(hass, entry)
    await _at(hass, frozen, datetime(2026, 12, 3, 11, 15, 1, tzinfo=UTC))
    await _at(hass, frozen, datetime(2026, 12, 3, 11, 15, 12, tzinfo=UTC))
    stored = hass_storage[f"{DOMAIN}.{ENTRY_ID}"]["data"]["window"]
    assert stored == {
        "start": "2026-12-03T11:15:00+00:00",
        "end": "2026-12-03T13:15:00+00:00",
        "share": 80.0,
    }

    assert await hass.config_entries.async_unload(entry.entry_id)
    mock_country(
        aioclient_mock,
        signal=newer(
            shares(soon=(NOON + 1, NOON + 9, 80), later=(NOON + 2, NOON + 10, 99)),
            30,
        ),
    )
    await setup_entry(hass, entry)
    # Without the stored window the search would pick 12:30 now.
    assert _sensor(hass).state == "2026-12-03T11:15:00+00:00"
    assert _binary(hass).state == STATE_ON


async def test_stored_window_of_another_length_is_dropped(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    berlin_time: None,
    aioclient_mock: AiohttpClientMocker,
    hass_storage: dict[str, Any],
) -> None:
    """After the length changed, a stored window no longer counts."""
    mock_country(aioclient_mock, signal=shares(later=(NOON + 4, NOON + 12, 90)))
    hass_storage[f"{DOMAIN}.{ENTRY_ID}"] = {
        "version": 1,
        "minor_version": 1,
        "key": f"{DOMAIN}.{ENTRY_ID}",
        "data": {
            "generated_at": None,
            "substitute": False,
            "intervals": [],
            "sources": [],
            "window": {
                "start": "2026-12-03T11:00:00+00:00",
                "end": "2026-12-03T11:30:00+00:00",
                "share": 50,
            },
        },
    }
    await setup_entry(hass, make_entry())
    assert _sensor(hass).state == "2026-12-03T12:00:00+00:00"


@pytest.mark.parametrize("value", ["broken", {"start": "x"}])
async def test_broken_stored_window_is_ignored(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    berlin_time: None,
    aioclient_mock: AiohttpClientMocker,
    hass_storage: dict[str, Any],
    value: Any,
) -> None:
    """An unreadable stored window does not stop the setup."""
    mock_country(aioclient_mock, signal=shares(later=(NOON + 4, NOON + 12, 90)))
    hass_storage[f"{DOMAIN}.{ENTRY_ID}"] = {
        "version": 1,
        "minor_version": 1,
        "key": f"{DOMAIN}.{ENTRY_ID}",
        "data": {
            "generated_at": None,
            "substitute": False,
            "intervals": [],
            "sources": [],
            "window": value,
        },
    }
    await setup_entry(hass, make_entry())
    assert _sensor(hass).state == "2026-12-03T12:00:00+00:00"


# --- action -----------------------------------------------------------------


async def _find(hass: HomeAssistant, **data: Any) -> dict[str, Any]:
    response = await hass.services.async_call(
        DOMAIN,
        SERVICE_FIND_GREENEST_WINDOW,
        {"config_entry_id": ENTRY_ID, **data},
        blocking=True,
        return_response=True,
    )
    assert isinstance(response, dict)
    return response


async def test_action_finds_a_window(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    berlin_time: None,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """The action takes any length and limits."""
    mock_country(
        aioclient_mock,
        signal=shares(a=(NOON + 4, NOON + 16, 70), b=(NOON + 20, NOON + 24, 90)),
    )
    await setup_entry(hass, make_entry())

    assert await _find(hass, duration="03:00:00") == {
        "start": "2026-12-03T13:00:00+01:00",
        "end": "2026-12-03T16:00:00+01:00",
        "share": 70.0,
        "duration_minutes": 180,
        "forecast_end": "2026-12-04T00:00:00+01:00",
    }
    one_hour = await _find(hass, duration={"hours": 1})
    assert one_hour["start"] == "2026-12-03T17:00:00+01:00"
    # Limits in local time without a zone.
    limited = await _find(
        hass,
        duration={"hours": 1},
        start_after="2026-12-03 13:10:00",
        end_before="2026-12-03 15:00:00",
    )
    assert limited["start"] == "2026-12-03T13:15:00+01:00"
    assert limited["end"] == "2026-12-03T14:15:00+01:00"
    # A start before now changes nothing.
    earlier = await _find(
        hass, duration={"hours": 1}, start_after="2026-12-03T00:00:00+01:00"
    )
    assert earlier["start"] == "2026-12-03T17:00:00+01:00"
    # Too long for the forecast: no window.
    empty = await _find(hass, duration={"hours": 20})
    assert empty["start"] is None
    assert empty["end"] is None
    assert empty["share"] is None


async def test_action_counts_real_time_across_a_clock_change(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    berlin_time: None,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The night the clocks go back has 3 hours between 01:00 and 03:00."""
    await setup_entry(hass, mock_config_entry)
    response = await _find(
        hass,
        duration="02:30:00",
        start_after="2026-10-25 01:00:00",
        end_before="2026-10-25 03:00:00",
    )
    assert response["start"] is None
    with pytest.raises(ServiceValidationError) as err:
        await _find(
            hass,
            duration="02:30:00",
            start_after="2027-03-28 01:00:00",
            end_before="2027-03-28 04:00:00",
        )
    assert err.value.translation_key == "invalid_range"


async def test_action_hourly_country_starts_ahead(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    berlin_time: None,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """At 12:45 a 30-minute window cannot start at 12:00 any more."""
    frozen.move_to(datetime(2026, 12, 3, 11, 45, tzinfo=UTC))
    mock_country(aioclient_mock, signal=be_shares(h12=90, h13=85), sources_status=500)
    await setup_entry(hass, make_entry("be", "Energy-Charts Belgium"))
    response = await _find(hass, duration="00:30:00")
    assert response["start"] == "2026-12-03T13:00:00+01:00"
    assert response["share"] == 85.0


@pytest.mark.parametrize(
    ("data", "key"),
    [
        ({"duration": "00:10:00"}, "invalid_duration"),
        ({"duration": "25:00:00"}, "invalid_duration"),
        (
            {
                "duration": "02:00:00",
                "start_after": "2026-12-03 14:00:00",
                "end_before": "2026-12-03 15:00:00",
            },
            "invalid_range",
        ),
        ({"duration": "02:00:00", "config_entry_id": "nope"}, "entry_not_found"),
    ],
)
async def test_action_rejects_bad_input(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    data: dict[str, Any],
    key: str,
) -> None:
    """Wrong lengths, ranges and entries are refused with a clear message."""
    await setup_entry(hass, mock_config_entry)
    with pytest.raises(ServiceValidationError) as err:
        await _find(hass, **data)
    assert err.value.translation_key == key


async def test_action_needs_a_loaded_entry(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """An unloaded entry cannot answer."""
    await setup_entry(hass, mock_config_entry)
    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    with pytest.raises(ServiceValidationError) as err:
        await _find(hass, duration="02:00:00")
    assert err.value.translation_key == "entry_not_loaded"

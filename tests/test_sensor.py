"""Tests for the sensors."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.energy_charts_signal.api import (
    SourceInterval,
    parse_signal,
    parse_sources,
)
from custom_components.energy_charts_signal.const import DOMAIN
from custom_components.energy_charts_signal.coordinator import CountryData
from custom_components.energy_charts_signal.sensor import (
    SIGNAL_STATES,
    EcsForecastEndSensor,
    EcsShareSensor,
    _other,
)

from .conftest import (
    NOW,
    entity_id,
    make_entry,
    mock_country,
    point_at,
    set_signals,
    setup_entry,
    signal_answer,
    sources_answer,
)


def _state(hass: HomeAssistant, key: str, country: str = "de") -> str:
    return hass.states.get(entity_id(hass, "sensor", key, country)).state


def _attrs(hass: HomeAssistant, key: str, country: str = "de") -> dict[str, object]:
    return dict(hass.states.get(entity_id(hass, "sensor", key, country)).attributes)


async def test_share_and_signal(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    berlin_time: None,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Share and signal of the current quarter hour, with the forecast."""
    await setup_entry(hass, mock_config_entry)
    data = signal_answer()
    now = point_at(data, NOW)

    assert float(_state(hass, "share")) == now["share"]
    attrs = _attrs(hass, "share")
    assert attrs["unit_of_measurement"] == "%"
    assert attrs["generated_at"] == data["generated_at"]
    assert attrs["substitute"] is False
    forecast = attrs["forecast"]
    assert isinstance(forecast, list)
    # From 12:00 local (the current quarter hour) to 23:45.
    assert len(forecast) == 48
    assert forecast[0] == {
        "start": "2026-12-03T12:00:00+01:00",
        "share": now["share"],
        "signal": "red",
    }
    assert "Fraunhofer" in str(attrs["attribution"])

    assert _state(hass, "signal") == "red"
    assert _attrs(hass, "signal")["code"] == 0
    assert _attrs(hass, "signal")["options"] == [
        "green",
        "yellow",
        "red",
        "grid_congestion",
    ]


async def test_attribute_times_use_the_time_zone_of_home_assistant(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    all_entities_enabled: None,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Times in attributes are local (tests default to US/Pacific)."""
    await setup_entry(hass, mock_config_entry)
    times = [
        _attrs(hass, "share")["forecast"][0]["start"],  # type: ignore[index]
        _attrs(hass, "share")["generated_at"],
        _attrs(hass, "solar_share")["forecast"][0]["start"],  # type: ignore[index]
        _attrs(hass, "greenest_24h")["end"],
        _attrs(hass, "greenest_24h")["window_end"],
        _attrs(hass, "greenest_today")["window_end"],
        _attrs(hass, "forecast_end")["generated_at"],
    ]
    assert all(str(value).endswith("-08:00") for value in times), times
    # The same moments as before, only written in local time.
    assert datetime.fromisoformat(str(times[0])) == datetime(
        2026, 12, 3, 11, 0, tzinfo=UTC
    )
    assert datetime.fromisoformat(str(times[1])) == datetime.fromisoformat(
        signal_answer()["generated_at"]
    )
    assert datetime.fromisoformat(str(times[4])) == datetime(
        2026, 12, 4, 11, 0, tzinfo=UTC
    )


async def test_share_names_forecast_end_and_interval_length(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    berlin_time: None,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The dashboard cards read where the forecast ends and how long a step is."""
    await setup_entry(hass, mock_config_entry)
    attrs = _attrs(hass, "share")
    assert attrs["forecast_end"] == "2026-12-04T00:00:00+01:00"
    assert attrs["interval_minutes"] == 15


async def test_share_interval_length_of_an_hourly_country(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    berlin_time: None,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Belgium sends hourly values, two days ahead."""
    mock_country(
        aioclient_mock, signal=signal_answer("be"), sources=sources_answer("be")
    )
    await setup_entry(hass, make_entry("be", "Energy-Charts Belgium"))
    attrs = _attrs(hass, "share", "be")
    assert attrs["forecast_end"] == "2026-12-05T00:00:00+01:00"
    assert attrs["interval_minutes"] == 60


def test_share_attributes_without_forecast() -> None:
    """Without intervals both attributes are None instead of failing."""
    coordinator = MagicMock()
    coordinator.country = "de"
    coordinator.data = CountryData()
    attrs = EcsShareSensor(coordinator).extra_state_attributes
    assert attrs["forecast_end"] is None
    assert attrs["interval_minutes"] is None
    assert attrs["forecast"] == []


def test_generated_at_is_not_recorded() -> None:
    """It changes with every fetch and would fill the database."""
    assert EcsShareSensor._unrecorded_attributes == {
        "forecast",
        "forecast_end",
        "generated_at",
    }
    assert EcsForecastEndSensor._unrecorded_attributes == {"generated_at"}


async def test_signal_states(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Each code has its state; a missing code makes the state unknown."""
    data = signal_answer()
    # 12:00 local is interval 48.
    set_signals(data, "." * 48 + "X")
    mock_country(aioclient_mock, signal=data)
    await setup_entry(hass, mock_config_entry)
    assert _state(hass, "signal") == "grid_congestion"
    assert _attrs(hass, "signal")["code"] == -1

    data["data"][48]["values"]["signal"] = None
    mock_country(aioclient_mock, signal=data)
    await mock_config_entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert _state(hass, "signal") == STATE_UNKNOWN
    # In the forecast a missing signal stays empty.
    forecast = _attrs(hass, "share")["forecast"]
    assert isinstance(forecast, list)
    assert forecast[0]["signal"] is None


async def test_greenest_times(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    berlin_time: None,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Highest share still ahead, today and in the next 24 hours."""
    await setup_entry(hass, mock_config_entry)
    forecast = parse_signal(signal_answer())
    ahead = [item for item in forecast.intervals if item.start > NOW]
    best = max(ahead, key=lambda item: item.share)

    for key in ("greenest_today", "greenest_24h"):
        assert datetime.fromisoformat(_state(hass, key)) == best.start
        attrs = _attrs(hass, key)
        assert attrs["share"] == best.share
        assert attrs["signal"] == SIGNAL_STATES[best.signal]
        assert attrs["end"] == dt_util.as_local(best.end).isoformat()
    # The German forecast ends at midnight: today is complete, 24 h not.
    assert _attrs(hass, "greenest_today")["window_complete"] is True
    assert _attrs(hass, "greenest_today")["window_end"] == "2026-12-04T00:00:00+01:00"
    assert _attrs(hass, "greenest_24h")["window_complete"] is False
    # 12:05 local: the window runs from the quarter hour, without seconds.
    assert _attrs(hass, "greenest_24h")["window_end"] == "2026-12-04T12:00:00+01:00"


async def test_greenest_time_unknown_at_the_end(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """In the last interval of the forecast nothing is left to compare."""
    frozen.move_to(datetime(2026, 12, 3, 22, 50, tzinfo=UTC))
    await setup_entry(hass, mock_config_entry)
    assert _state(hass, "greenest_24h") == STATE_UNKNOWN
    assert _attrs(hass, "greenest_24h")["share"] is None
    assert _attrs(hass, "greenest_24h")["end"] is None


async def test_next_green_phase(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    berlin_time: None,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Greece is green now: the next phase is the one after the current."""
    mock_country(aioclient_mock, signal=signal_answer("gr"), sources_status=500)
    await setup_entry(hass, make_entry("gr", "Energy-Charts Greece"))
    # 13:05 in Greece: the green run ends at 17:00, the next one runs
    # from 00:00 to 07:00 Greek time. The attributes use the time zone of
    # Home Assistant (here Berlin), not the one of the country.
    assert datetime.fromisoformat(_state(hass, "next_green", "gr")) == datetime(
        2026, 12, 3, 22, 0, tzinfo=UTC
    )
    attrs = _attrs(hass, "next_green", "gr")
    assert attrs["end"] == "2026-12-04T06:00:00+01:00"
    assert attrs["duration_minutes"] == 420


async def test_next_green_phase_split_by_a_gap(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    berlin_time: None,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """A gap in the forecast starts a new phase; none ahead means unknown."""
    data = signal_answer()
    # Red now (12:00), green 12:30-13:00, a missing 13:00, green from 13:15.
    set_signals(data, "." * 48 + "rrGGrG")
    del data["data"][52]
    mock_country(aioclient_mock, signal=data)
    await setup_entry(hass, mock_config_entry)
    assert _state(hass, "next_green") == "2026-12-03T11:30:00+00:00"
    assert _attrs(hass, "next_green")["end"] == "2026-12-03T13:00:00+01:00"
    assert _attrs(hass, "next_green")["duration_minutes"] == 30

    mock_country(aioclient_mock)
    await mock_config_entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert _state(hass, "next_green") == STATE_UNKNOWN
    attrs = _attrs(hass, "next_green")
    assert (attrs["end"], attrs["duration_minutes"]) == (None, None)


async def test_forecast_end_is_disabled_by_default(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Few users need the end of the forecast: the sensor starts disabled."""
    await setup_entry(hass, mock_config_entry)
    entry = er.async_get(hass).async_get(entity_id(hass, "sensor", "forecast_end"))
    assert entry is not None
    assert entry.disabled_by is er.RegistryEntryDisabler.INTEGRATION
    assert hass.states.get(entry.entity_id) is None
    # The other sensors are enabled.
    assert _state(hass, "share") != STATE_UNAVAILABLE


async def test_forecast_end(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    all_entities_enabled: None,
    berlin_time: None,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Diagnostic sensor with the end of the forecast."""
    await setup_entry(hass, mock_config_entry)
    assert _state(hass, "forecast_end") == "2026-12-03T23:00:00+00:00"
    assert (
        _attrs(hass, "forecast_end")["generated_at"]
        == (signal_answer()["generated_at"])
    )
    entry = er.async_get(hass).async_get(entity_id(hass, "sensor", "forecast_end"))
    assert entry is not None
    assert entry.entity_category is er.EntityCategory.DIAGNOSTIC


async def test_forecast_end_without_generated_at(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    all_entities_enabled: None,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Without generated_at the attributes say so."""
    data = signal_answer()
    del data["generated_at"]
    mock_country(aioclient_mock, signal=data)
    await setup_entry(hass, mock_config_entry)
    assert _attrs(hass, "forecast_end")["generated_at"] is None
    assert _attrs(hass, "share")["generated_at"] is None


async def test_source_shares(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    all_entities_enabled: None,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Solar and wind of the current quarter hour, with their forecast."""
    await setup_entry(hass, mock_config_entry)
    sources = parse_sources(sources_answer())
    (now,) = [item for item in sources.intervals if item.start <= NOW < item.end]
    assert now.wind_onshore is not None
    assert now.wind_offshore is not None
    assert float(_state(hass, "solar_share")) == now.solar
    assert float(_state(hass, "wind_onshore_share")) == now.wind_onshore
    assert float(_state(hass, "wind_offshore_share")) == now.wind_offshore
    wind = round(now.wind_onshore + now.wind_offshore, 1)
    assert float(_state(hass, "wind_share")) == wind
    assert _attrs(hass, "wind_share")["forecast"][0]["share"] == wind
    # The rest of the renewable share: hydro, biomass and the like.
    assert now.renewable is not None
    assert now.solar is not None
    other = round(now.renewable - now.solar - wind, 1)
    assert float(_state(hass, "other_share")) == other
    other_forecast = _attrs(hass, "other_share")["forecast"]
    assert isinstance(other_forecast, list)
    assert other_forecast[0]["share"] == other
    # After sunset too: solar counts as 0 %.
    assert other_forecast[-1]["share"] is not None
    forecast = _attrs(hass, "solar_share")["forecast"]
    assert isinstance(forecast, list)
    assert forecast[0] == {
        "start": dt_util.as_local(now.start).isoformat(),
        "share": now.solar,
    }
    # After sunset the padded tail shows 0 %.
    assert forecast[-1]["share"] == 0.0


async def test_no_offshore_wind_for_austria(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """A country without offshore wind gets no offshore sensor."""
    mock_country(
        aioclient_mock, signal=signal_answer("at"), sources=sources_answer("at")
    )
    entry = make_entry("at", "Energy-Charts Austria")
    await setup_entry(hass, entry)
    assert (
        er.async_get(hass).async_get_entity_id(
            "sensor", DOMAIN, "at_wind_offshore_share"
        )
        is None
    )
    # Without offshore wind, the wind share is the onshore share.
    sources = parse_sources(sources_answer("at"))
    (now,) = [item for item in sources.intervals if item.start <= NOW < item.end]
    assert float(_state(hass, "wind_share", "at")) == now.wind_onshore
    forecast = _attrs(hass, "wind_share", "at")["forecast"]
    assert isinstance(forecast, list)
    assert all(point["share"] is not None for point in forecast)
    assert now.renewable is not None
    assert now.solar is not None
    assert float(_state(hass, "other_share", "at")) == round(
        now.renewable - now.solar - now.wind_onshore, 1
    )

    # A later update with offshore values does not matter before it has them.
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert (
        er.async_get(hass).async_get_entity_id(
            "sensor", DOMAIN, "at_wind_offshore_share"
        )
        is None
    )


@pytest.mark.parametrize(
    ("missing", "present"),
    [
        # Norway has no solar share, Czechia and Slovakia no onshore wind
        # (and so no wind share either).
        ("solar_share", "wind_share"),
        ("wind_onshore_share", "solar_share"),
        ("wind_share", "solar_share"),
        ("other_share", "solar_share"),
    ],
)
async def test_no_sensor_for_a_series_the_api_does_not_have(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    missing: str,
    present: str,
) -> None:
    """The API sends null for such a series: no sensor that is never available."""
    sources = sources_answer()
    series = {"wind_share": "wind_onshore_share", "other_share": "ren_share"}
    sources[series.get(missing, missing)] = None
    mock_country(aioclient_mock, sources=sources)
    await setup_entry(hass, mock_config_entry)
    registry = er.async_get(hass)
    assert registry.async_get_entity_id("sensor", DOMAIN, f"de_{missing}") is None
    assert _state(hass, present) != STATE_UNAVAILABLE

    # Still missing after the next update: nothing is added.
    await mock_config_entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert registry.async_get_entity_id("sensor", DOMAIN, f"de_{missing}") is None


async def test_offshore_wind_added_once_known(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    all_entities_enabled: None,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Shares missing at setup: their sensors come with the first data."""
    caplog.set_level(logging.DEBUG)
    mock_country(aioclient_mock, sources_status=500)
    await setup_entry(hass, mock_config_entry)
    registry = er.async_get(hass)
    keys = (
        "solar_share",
        "wind_share",
        "wind_onshore_share",
        "wind_offshore_share",
        "other_share",
    )
    for key in keys:
        assert registry.async_get_entity_id("sensor", DOMAIN, f"de_{key}") is None

    mock_country(aioclient_mock)
    frozen.tick(timedelta(minutes=15))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    for key in keys:
        assert _state(hass, key) != STATE_UNAVAILABLE
        assert f"de: Values for {key} arrived, adding the sensor" in caplog.text

    # Once registered, it is set up again at once, even without shares.
    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    mock_country(aioclient_mock, sources_status=500)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(entity_id(hass, "sensor", "wind_offshore_share"))


async def test_wind_details_are_disabled_by_default(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Most users need only the wind share: onshore and offshore start disabled."""
    await setup_entry(hass, mock_config_entry)
    registry = er.async_get(hass)
    for key in ("wind_onshore_share", "wind_offshore_share"):
        entry = registry.async_get(entity_id(hass, "sensor", key))
        assert entry is not None
        assert entry.disabled_by is er.RegistryEntryDisabler.INTEGRATION
        assert hass.states.get(entry.entity_id) is None
    assert _state(hass, "wind_share") != STATE_UNAVAILABLE
    assert _state(hass, "solar_share") != STATE_UNAVAILABLE


async def test_wind_details_stay_enabled_in_existing_entries(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Sensors registered by an older version keep their enabled state."""
    mock_config_entry.add_to_hass(hass)
    registry = er.async_get(hass)
    for key in ("wind_onshore_share", "wind_offshore_share"):
        registry.async_get_or_create(
            "sensor", DOMAIN, f"de_{key}", config_entry=mock_config_entry
        )
    await setup_entry(hass, mock_config_entry)
    for key in ("wind_onshore_share", "wind_offshore_share"):
        assert _state(hass, key) != STATE_UNAVAILABLE


async def test_wind_share_unknown_when_offshore_ends_early(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Like Portugal: a shorter offshore series must not lower the sum."""
    sources = sources_answer()
    seconds = sources["unix_seconds"]
    now_index = next(
        index
        for index, second in enumerate(seconds)
        if datetime.fromtimestamp(second, UTC)
        <= NOW
        < datetime.fromtimestamp(seconds[index + 1], UTC)
    )
    sources["wind_offshore_share"] = sources["wind_offshore_share"][: now_index + 2]
    mock_country(aioclient_mock, sources=sources)
    await setup_entry(hass, mock_config_entry)

    assert _state(hass, "wind_share") != STATE_UNAVAILABLE
    forecast = _attrs(hass, "wind_share")["forecast"]
    assert isinstance(forecast, list)
    assert [point["share"] is None for point in forecast[:3]] == [False, False, True]
    assert forecast[-1]["share"] is None

    # Once the current interval is past the end of the offshore series.
    frozen.tick(timedelta(minutes=30))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert _state(hass, "wind_share") == STATE_UNAVAILABLE
    # Without the wind share, the rest is unknown as well.
    assert _state(hass, "other_share") == STATE_UNAVAILABLE


def _source(**shares: float | None) -> SourceInterval:
    values: dict[str, float | None] = {
        "solar": 1.0,
        "wind_onshore": 2.0,
        "wind_offshore": None,
        "renewable": 10.0,
    }
    values.update(shares)
    return SourceInterval(start=NOW, end=NOW + timedelta(minutes=15), **values)


@pytest.mark.parametrize(
    ("item", "offshore", "expected"),
    [
        (_source(), False, 7.0),
        (_source(wind_offshore=0.5), True, 6.5),
        # Rounded parts can add up to slightly more than the whole.
        (_source(renewable=2.9), False, 0.0),
        (_source(renewable=None), False, None),
        (_source(solar=None), False, None),
        (_source(wind_onshore=None), False, None),
        (_source(), True, None),
    ],
)
def test_other_share(
    item: SourceInterval, offshore: bool, expected: float | None
) -> None:
    """The renewable share minus solar and wind, never below 0 %."""
    assert _other(item, offshore) == expected

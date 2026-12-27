"""Tests for fetching, merging, keeping and storing the forecast."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import (
    UpdateFailed,
    UpdateFailedUnreachable,
)
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.energy_charts_signal.api import (
    SIGNAL_URL,
    SOURCES_URL,
    Interval,
    SignalForecast,
)
from custom_components.energy_charts_signal.const import CONF_POSTAL_CODE, DOMAIN
from custom_components.energy_charts_signal.coordinator import (
    ISSUE_SIGNAL_DEPRECATED,
    ISSUE_SOURCES_DEPRECATED,
    CountryData,
    merge_signal,
)

from .conftest import (
    NOW,
    calls,
    entity_id,
    mock_country,
    point_at,
    setup_entry,
    signal_answer,
    sources_answer,
)

# --- merge_signal ---------------------------------------------------------

T0 = datetime(2026, 12, 3, 10, 0, tzinfo=UTC)
Q = timedelta(minutes=15)


def _interval(index: int, share: float) -> Interval:
    start = T0 + index * Q
    return Interval(start=start, end=start + Q, share=share, signal=0)


def _forecast(generated: datetime | None, *items: Interval) -> SignalForecast:
    return SignalForecast(
        intervals=items, generated_at=generated, substitute=False, deprecated=False
    )


def test_merge_newer_answer_replaces_values() -> None:
    """A newer forecast wins; intervals only the old one has are kept."""
    old = CountryData(intervals=(_interval(0, 10), _interval(1, 11)), generated_at=T0)
    new = _forecast(T0 + Q, _interval(1, 21), _interval(2, 22))
    intervals, generated = merge_signal(old, new, T0)
    assert [item.share for item in intervals] == [10, 21, 22]
    assert generated == T0 + Q


def test_merge_older_answer_only_adds() -> None:
    """A cached older forecast does not overwrite newer values."""
    old = CountryData(intervals=(_interval(0, 10), _interval(1, 11)), generated_at=T0)
    new = _forecast(T0 - Q, _interval(1, 21), _interval(2, 22))
    intervals, generated = merge_signal(old, new, T0)
    assert [item.share for item in intervals] == [10, 11, 22]
    assert generated == T0


def test_merge_without_generated_at_keeps_the_known_one() -> None:
    """An answer without a time counts as newer but does not clear the time."""
    old = CountryData(intervals=(_interval(0, 10),), generated_at=T0)
    intervals, generated = merge_signal(old, _forecast(None, _interval(0, 20)), T0)
    assert [item.share for item in intervals] == [20]
    assert generated == T0


def test_merge_drops_intervals_older_than_a_day() -> None:
    """Old intervals do not pile up in .storage."""
    old = CountryData(intervals=(_interval(0, 10),), generated_at=T0)
    intervals, _ = merge_signal(
        old, _forecast(T0, _interval(200, 1)), T0 + timedelta(hours=25)
    )
    assert [item.share for item in intervals] == [1]


# --- updates --------------------------------------------------------------


async def _next_update(hass: HomeAssistant, frozen: FrozenDateTimeFactory) -> None:
    frozen.tick(timedelta(minutes=15))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def test_postal_code_is_sent(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The postal code from the options goes along with every signal request."""
    mock_config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        mock_config_entry, options={CONF_POSTAL_CODE: "10117"}
    )
    await setup_entry(hass, mock_config_entry)
    (call,) = calls(mock_api, SIGNAL_URL)
    assert str(call[1]).endswith("country=de&postal_code=10117")
    (call,) = calls(mock_api, SOURCES_URL)
    assert "postal_code" not in str(call[1])


async def test_update_failure_keeps_the_forecast(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """While the API is down the kept forecast is shown; logged once."""
    await setup_entry(hass, mock_config_entry)
    share = entity_id(hass, "sensor", "share")

    mock_api.clear_requests()
    mock_api.get(SIGNAL_URL, status=500)
    await _next_update(hass, frozen)
    await _next_update(hass, frozen)
    now = NOW + timedelta(minutes=30)
    assert (
        float(hass.states.get(share).state) == point_at(signal_answer(), now)["share"]
    )
    assert caplog.text.count("keeping the previous forecast") == 1
    coordinator = mock_config_entry.runtime_data.coordinator
    assert coordinator.using_previous_forecast

    mock_country(mock_api)
    await _next_update(hass, frozen)
    assert not coordinator.using_previous_forecast
    assert "Updates work again" in caplog.text


def _own_log(caplog: pytest.LogCaptureFixture) -> str:
    """Everything the integration logged, tracebacks included."""
    return "\n".join(
        caplog.handler.format(record)
        for record in caplog.records
        if record.name.startswith(f"custom_components.{DOMAIN}")
    )


async def test_debug_log_tells_what_was_fetched_without_the_postal_code(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Each line names the country; the postal code never appears."""
    caplog.set_level(logging.DEBUG)
    mock_config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        mock_config_entry, options={CONF_POSTAL_CODE: "10117"}
    )
    await setup_entry(hass, mock_config_entry)
    log = _own_log(caplog)
    assert f"de: GET {SIGNAL_URL} answered HTTP 200 in" in log
    assert "(postal code sent: yes)" in log
    assert (
        "de: Signal generated at 2026-12-03T16:55:28+01:00: 96 intervals of "
        "15 min from 2026-12-02T23:00:00+00:00 to 2026-12-03T23:00:00+00:00, "
        "substitute values: no"
    ) in log
    assert "de: Solar and wind shares: 96 intervals up to" in log
    assert "de: The forecast now covers 2026-12-02T23:00:00+00:00 to" in log

    # A rate limit, an outage while the forecast lasts, and the recovery.
    mock_api.clear_requests()
    mock_api.get(SIGNAL_URL, status=429, headers={"Retry-After": "30"})
    await _next_update(hass, frozen)
    mock_api.clear_requests()
    mock_api.get(SIGNAL_URL, exc=TimeoutError())
    await _next_update(hass, frozen)
    mock_country(mock_api, sources_status=500)
    await _next_update(hass, frozen)
    log = _own_log(caplog)
    assert (
        "de: Update failed, keeping the previous forecast: "
        f"GET {SIGNAL_URL} answered HTTP 429 (retry after 30.0)"
    ) in log
    assert f"de: Update still failing: GET {SIGNAL_URL} timed out" in log
    assert "de: Updates work again" in log
    assert "de: Could not fetch the solar and wind shares" in log
    assert "10117" not in log
    assert "postal_code" not in log


async def test_older_answer_is_logged(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The API at times sends an older forecast than the one already known."""
    caplog.set_level(logging.DEBUG)
    await setup_entry(hass, mock_config_entry)
    assert "older than" not in caplog.text

    older = signal_answer()
    older["generated_at"] = "2026-12-03T16:40:00+01:00"
    mock_country(mock_api, signal=older)
    await _next_update(hass, frozen)
    assert (
        "de: This answer is older than the forecast already known "
        "(generated at 2026-12-03T16:55:28+01:00); it only fills gaps"
    ) in caplog.text


async def test_missing_current_interval_is_logged(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The log says why the entities are unavailable after a good fetch."""
    caplog.set_level(logging.DEBUG)
    data = signal_answer()
    # 12:00 local, the interval running at NOW, is interval 48.
    del data["data"][48]
    mock_country(aioclient_mock, signal=data)
    await setup_entry(hass, mock_config_entry)
    assert hass.states.get(entity_id(hass, "sensor", "share")).state == (
        STATE_UNAVAILABLE
    )
    assert (
        "de: The forecast does not cover the current interval, "
        "the entities are unavailable"
    ) in caplog.text


async def test_empty_answer_counts_as_failure(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """A country that suddenly sends no data keeps its last forecast."""
    await setup_entry(hass, mock_config_entry)
    mock_country(mock_api, signal=signal_answer("uk"))
    await _next_update(hass, frozen)
    coordinator = mock_config_entry.runtime_data.coordinator
    assert coordinator.using_previous_forecast
    assert hass.states.get(entity_id(hass, "sensor", "share")).state != (
        STATE_UNAVAILABLE
    )


async def test_answer_older_than_a_day_counts_as_failure(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """An API that only sends old data must not crash the update."""
    frozen.move_to(datetime(2026, 12, 6, 12, 0, tzinfo=UTC))
    mock_config_entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    assert mock_config_entry.state is ConfigEntryState.SETUP_RETRY
    assert "Unexpected error" not in caplog.text
    assert "only data older than a day" in caplog.text


async def test_failure_after_the_forecast_ends(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Once the kept forecast is over, the entities go unavailable."""
    await setup_entry(hass, mock_config_entry)
    mock_api.clear_requests()
    mock_api.get(SIGNAL_URL, status=429, headers={"Retry-After": "120"})
    frozen.move_to(datetime(2026, 12, 4, 0, 0, tzinfo=UTC))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    coordinator = mock_config_entry.runtime_data.coordinator
    assert not coordinator.last_update_success
    assert hass.states.get(entity_id(hass, "sensor", "share")).state == (
        STATE_UNAVAILABLE
    )
    # The error is translatable and names the reason.
    error = coordinator.last_exception
    assert isinstance(error, UpdateFailed)
    assert error.translation_domain == DOMAIN
    assert error.translation_key == "update_failed"
    assert error.translation_placeholders == {
        "error": f"GET {SIGNAL_URL} answered HTTP 429 (retry after 120.0)"
    }


@pytest.mark.parametrize(
    ("kwargs", "key", "error", "outage"),
    [
        ({"status": 503}, "server_error", f"GET {SIGNAL_URL} answered HTTP 503", True),
        ({"exc": TimeoutError()}, "unreachable", f"GET {SIGNAL_URL} timed out", True),
        (
            {"status": 404},
            "update_failed",
            f"GET {SIGNAL_URL} answered HTTP 404",
            False,
        ),
    ],
)
async def test_failure_message_names_an_outage(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
    kwargs: dict[str, Any],
    key: str,
    error: str,
    outage: bool,
) -> None:
    """When Energy-Charts is down, the message says so; other errors do not.

    Home Assistant logs an outage at info level and other errors as errors.
    """
    await setup_entry(hass, mock_config_entry)
    mock_api.clear_requests()
    mock_api.get(SIGNAL_URL, **kwargs)
    frozen.move_to(datetime(2026, 12, 4, 0, 0, tzinfo=UTC))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    exc = mock_config_entry.runtime_data.coordinator.last_exception
    assert isinstance(exc, UpdateFailed)
    assert isinstance(exc, UpdateFailedUnreachable) is outage
    assert exc.translation_key == key
    assert exc.translation_placeholders == {"error": error}
    (record,) = [
        record
        for record in caplog.records
        if record.name.endswith("energy_charts_signal.coordinator")
        and str(exc) in record.getMessage()
    ]
    assert record.levelno == (logging.INFO if outage else logging.ERROR)


@pytest.mark.parametrize(
    ("kwargs", "level", "hint"),
    [
        ({"status": 503}, logging.INFO, "an outage at Energy-Charts"),
        ({"exc": TimeoutError()}, logging.INFO, "internet connection"),
        ({"status": 404}, logging.WARNING, "answered HTTP 404"),
        ({"status": 429}, logging.WARNING, "answered HTTP 429"),
    ],
)
async def test_kept_forecast_log_names_an_outage(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
    kwargs: dict[str, Any],
    level: int,
    hint: str,
) -> None:
    """An outage is logged at info level and named; other errors are warnings."""
    await setup_entry(hass, mock_config_entry)
    mock_api.clear_requests()
    mock_api.get(SIGNAL_URL, **kwargs)
    await _next_update(hass, frozen)
    (record,) = [
        record
        for record in caplog.records
        if "keeping the previous forecast" in record.getMessage()
    ]
    assert record.levelno == level
    assert hint in record.getMessage()


async def test_other_error_during_an_outage_is_warned_about(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The info line about an outage does not swallow a later real problem."""
    await setup_entry(hass, mock_config_entry)
    for status in (503, 503, 404, 404, 503):
        mock_api.clear_requests()
        mock_api.get(SIGNAL_URL, status=status)
        await _next_update(hass, frozen)
    assert [
        (record.levelno, record.getMessage().split("HTTP ")[1][:3])
        for record in caplog.records
        if "keeping the previous forecast" in record.getMessage()
    ] == [(logging.INFO, "503"), (logging.WARNING, "404")]


@pytest.mark.parametrize(
    ("statuses", "expected"),
    [
        (
            (503, 503, 404, 404, 503, 404),
            [(logging.INFO, "503"), (logging.WARNING, "404")],
        ),
        ((404, 503, 404), [(logging.ERROR, "404")]),
        (
            (503, 404, 200, 503, 404),
            [
                (logging.INFO, "503"),
                (logging.WARNING, "404"),
                (logging.INFO, "503"),
                (logging.WARNING, "404"),
            ],
        ),
    ],
)
async def test_other_error_after_the_forecast_ends_is_warned_about(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
    statuses: tuple[int, ...],
    expected: list[tuple[int, str]],
) -> None:
    """Home Assistant logs only the first failure in a row, here the outage.

    The integration has to warn about the other error itself, but only once.
    """
    await setup_entry(hass, mock_config_entry)
    frozen.move_to(datetime(2026, 12, 4, 0, 0, tzinfo=UTC))
    for status in statuses:
        mock_country(mock_api)
        if status != 200:
            mock_api.clear_requests()
            mock_api.get(SIGNAL_URL, status=status)
        await _next_update(hass, frozen)
    assert [
        (record.levelno, record.getMessage().split("answered HTTP ")[1][:3])
        for record in caplog.records
        if record.levelno >= logging.INFO and "answered HTTP" in record.getMessage()
    ] == expected


async def test_sources_failure_keeps_the_signal(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Without solar and wind shares only their sensors are missing."""
    mock_country(aioclient_mock, sources_status=500)
    await setup_entry(hass, mock_config_entry)
    assert mock_config_entry.state is ConfigEntryState.LOADED
    assert hass.states.get(entity_id(hass, "sensor", "share")).state != (
        STATE_UNAVAILABLE
    )
    assert (
        er.async_get(hass).async_get_entity_id("sensor", DOMAIN, "de_solar_share")
        is None
    )
    assert mock_config_entry.runtime_data.coordinator.data.sources_failed


async def test_sources_failure_keeps_the_last_shares(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """A failed fetch of the shares keeps the ones fetched before."""
    await setup_entry(hass, mock_config_entry)
    solar = entity_id(hass, "sensor", "solar_share")
    before = hass.states.get(solar).state
    mock_country(mock_api, sources_status=429)
    await _next_update(hass, frozen)
    assert hass.states.get(solar).state != STATE_UNAVAILABLE
    assert before != STATE_UNAVAILABLE


async def test_deprecated_endpoints_raise_a_repair_issue(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """An announced shutdown shows in Repairs and goes away when withdrawn."""
    signal = signal_answer()
    signal["deprecated"] = True
    sources = sources_answer()
    sources["deprecated"] = True
    mock_country(mock_api, signal=signal, sources=sources)
    await setup_entry(hass, mock_config_entry)
    issues = ir.async_get(hass)
    assert issues.async_get_issue(DOMAIN, ISSUE_SIGNAL_DEPRECATED) is not None
    assert issues.async_get_issue(DOMAIN, ISSUE_SOURCES_DEPRECATED) is not None

    mock_country(mock_api)
    await _next_update(hass, frozen)
    assert issues.async_get_issue(DOMAIN, ISSUE_SIGNAL_DEPRECATED) is None
    assert issues.async_get_issue(DOMAIN, ISSUE_SOURCES_DEPRECATED) is None


# --- storage --------------------------------------------------------------


async def test_stored_forecast_bridges_an_outage_after_restart(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    hass_storage: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """After a restart with the API down the stored forecast is shown."""
    caplog.set_level(logging.DEBUG)
    await setup_entry(hass, mock_config_entry)
    frozen.tick(timedelta(seconds=11))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    stored = hass_storage[f"{DOMAIN}.{mock_config_entry.entry_id}"]["data"]
    assert len(stored["intervals"]) == 96
    assert stored["sources"]

    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    mock_api.clear_requests()
    mock_api.get(SIGNAL_URL, status=500)
    mock_api.get(SOURCES_URL, status=500)
    await setup_entry(hass, mock_config_entry)

    assert mock_config_entry.state is ConfigEntryState.LOADED
    assert "de: Loaded the stored forecast up to 2026-12-03T23:00:00+00:00" in (
        caplog.text
    )
    coordinator = mock_config_entry.runtime_data.coordinator
    assert coordinator.using_previous_forecast
    assert coordinator.data.generated_at == datetime.fromisoformat(
        signal_answer()["generated_at"]
    )
    assert hass.states.get(entity_id(hass, "sensor", "solar_share")).state != (
        STATE_UNAVAILABLE
    )


@pytest.mark.parametrize(
    "stored",
    [
        {"generated_at": None},
        {"generated_at": None, "substitute": False, "intervals": [{"start": 1}]},
    ],
)
async def test_broken_store_is_ignored(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    mock_api: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    hass_storage: dict[str, Any],
    stored: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """An unreadable store does not stop the setup."""
    caplog.set_level(logging.DEBUG)
    hass_storage[f"{DOMAIN}.{mock_config_entry.entry_id}"] = {
        "version": 1,
        "minor_version": 1,
        "key": f"{DOMAIN}.{mock_config_entry.entry_id}",
        "data": stored,
    }
    await setup_entry(hass, mock_config_entry)
    assert mock_config_entry.state is ConfigEntryState.LOADED
    assert "de: Ignoring the stored forecast" in caplog.text


async def test_store_with_unknown_values_loads(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    hass_storage: dict[str, Any],
) -> None:
    """Missing signal, time and shares are stored and read back as unknown."""
    start = NOW.replace(minute=0)
    hass_storage[f"{DOMAIN}.{mock_config_entry.entry_id}"] = {
        "version": 1,
        "minor_version": 1,
        "key": f"{DOMAIN}.{mock_config_entry.entry_id}",
        "data": {
            "generated_at": None,
            "substitute": True,
            "intervals": [
                {
                    "start": start.isoformat(),
                    "end": (start + timedelta(hours=1)).isoformat(),
                    "share": 42,
                    "signal": None,
                }
            ],
            "sources": [
                {
                    "start": start.isoformat(),
                    "end": (start + timedelta(hours=1)).isoformat(),
                    "solar": 1,
                    "wind_onshore": None,
                    "wind_offshore": None,
                }
            ],
        },
    }
    aioclient_mock.get(SIGNAL_URL, status=500)
    aioclient_mock.get(SOURCES_URL, status=500)
    await setup_entry(hass, mock_config_entry)
    data = mock_config_entry.runtime_data.coordinator.data
    assert data.generated_at is None
    assert data.substitute is True
    assert data.intervals[0].signal is None
    assert data.sources[0].solar == 1.0
    # Stored before the renewable share was kept with the sources.
    assert data.sources[0].renewable is None
    assert hass.states.get(entity_id(hass, "sensor", "signal")).state == "unknown"

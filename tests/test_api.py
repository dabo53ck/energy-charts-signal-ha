"""Tests for the API client and the parsing of its answers."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Any

import aiohttp
import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.energy_charts_signal.api import (
    PRICE_URL,
    SIGNAL_URL,
    SOURCES_URL,
    EcsClient,
    EcsConnectionError,
    EcsError,
    EcsRateLimitError,
    EcsResponseError,
    EcsServerError,
    EcsUnavailableError,
    parse_price,
    parse_signal,
    parse_sources,
)

from .conftest import price_answer, signal_answer, sources_answer

# --- parse_signal ---------------------------------------------------------


def test_parse_signal_germany() -> None:
    """96 quarter hours of today, in UTC, with the metadata of the answer."""
    forecast = parse_signal(signal_answer("de"))
    assert len(forecast.intervals) == 96
    first = forecast.intervals[0]
    assert first.start == datetime(2026, 12, 2, 23, 0, tzinfo=UTC)
    assert first.end - first.start == timedelta(minutes=15)
    assert (first.share, first.signal) == (31.2, 0)
    assert forecast.generated_at == datetime.fromisoformat("2026-12-03T16:55:28+01:00")
    assert forecast.substitute is False
    assert forecast.deprecated is False


def test_parse_signal_hourly() -> None:
    """Belgium sends hours; the interval length comes from the answer."""
    forecast = parse_signal(signal_answer("be"))
    assert len(forecast.intervals) == 48
    assert {item.end - item.start for item in forecast.intervals} == {
        timedelta(hours=1)
    }


def test_parse_signal_without_data() -> None:
    """The United Kingdom has no data: an empty forecast, no error."""
    forecast = parse_signal(signal_answer("uk"))
    assert forecast.intervals == ()
    assert forecast.deprecated is False


def test_parse_signal_skips_bad_points_and_reads_flags() -> None:
    """Points without a share or time are left out; flags as strings or bools."""
    data: dict[str, Any] = {
        "interval_minutes": None,
        "generated_at": "not a time",
        "attributes": {"substitute": "true"},
        "deprecated": True,
        "data": [
            "not an object",
            {"timestamp": "2026-12-03T00:00:00", "values": {"share": 1}},
            {"timestamp": "garbage", "values": {"share": 1}},
            {"timestamp": 5, "values": {"share": 1}},
            {"timestamp": "2026-12-03T00:00:00+01:00", "values": "x"},
            {"timestamp": "2026-12-03T00:15:00+01:00", "values": {"share": None}},
            {"timestamp": "2026-12-03T00:30:00+01:00", "values": {"share": True}},
            {
                "timestamp": "2026-12-03T00:45:00+01:00",
                "values": {"share": 128.7, "signal": 7},
            },
            {
                "timestamp": "2026-12-03T00:30:00+01:00",
                "values": {"share": 50, "signal": True},
            },
            {
                "timestamp": "2026-12-03T01:00:00+01:00",
                "values": {"share": 12.5, "signal": -1},
            },
        ],
    }
    forecast = parse_signal(data)
    assert [(item.share, item.signal) for item in forecast.intervals] == [
        (50.0, None),
        (128.7, None),
        (12.5, -1),
    ]
    # Without interval_minutes, an interval is 15 minutes long.
    assert forecast.intervals[0].end - forecast.intervals[0].start == timedelta(
        minutes=15
    )
    assert forecast.generated_at is None
    assert forecast.substitute is True
    assert forecast.deprecated is True


def test_parse_signal_without_attributes() -> None:
    """Missing attributes mean: no substitute values."""
    assert parse_signal({"data": []}).substitute is False


@pytest.mark.parametrize("data", [[], {"data": {}}, {"no": "data"}])
def test_parse_signal_rejects_other_shapes(data: Any) -> None:
    """Anything but an object with a data list is an error."""
    with pytest.raises(EcsResponseError):
        parse_signal(data)


# --- parse_sources --------------------------------------------------------


def test_parse_sources_pads_solar_with_zero() -> None:
    """Solar ends after sunset; the rest of the day counts as 0 %."""
    data = sources_answer("de")
    assert len(data["solar_share"]) < len(data["unix_seconds"])
    forecast = parse_sources(data)
    assert len(forecast.intervals) == len(data["unix_seconds"])
    last = forecast.intervals[-1]
    assert last.solar == 0.0
    assert last.wind_onshore == data["wind_onshore_share"][-1]
    assert last.wind_offshore == data["wind_offshore_share"][-1]
    assert last.renewable == data["ren_share"][-1]
    assert last.end - last.start == timedelta(minutes=15)
    assert forecast.substitute is False
    assert forecast.deprecated is False


def test_parse_sources_without_offshore_wind() -> None:
    """Austria has no offshore wind: null for the whole series."""
    forecast = parse_sources(sources_answer("at"))
    assert all(item.wind_offshore is None for item in forecast.intervals)
    assert any(item.wind_onshore for item in forecast.intervals)


def test_parse_sources_hourly() -> None:
    """Belgium sends hours."""
    forecast = parse_sources(sources_answer("be"))
    assert forecast.intervals[0].end - forecast.intervals[0].start == timedelta(hours=1)


def test_parse_sources_missing_series_stay_unknown() -> None:
    """Without a solar series nothing is padded; short wind series end early."""
    forecast = parse_sources(
        {
            "unix_seconds": [1764716400, 1764717300],
            "wind_onshore_share": [3.5],
            "substitute": "true",
            "deprecated": True,
        }
    )
    first, second = forecast.intervals
    assert (first.solar, first.wind_onshore) == (None, 3.5)
    assert (second.solar, second.wind_onshore) == (None, None)
    assert first.renewable is None
    assert forecast.substitute is True
    assert forecast.deprecated is True


def test_parse_sources_single_point() -> None:
    """One point alone gets the default length of 15 minutes."""
    (item,) = parse_sources(
        {"unix_seconds": [1764716400], "solar_share": [1]}
    ).intervals
    assert item.end - item.start == timedelta(minutes=15)
    assert item.solar == 1.0


@pytest.mark.parametrize(
    "data",
    [[], {"unix_seconds": None}, {"unix_seconds": [1, "2"]}, {"unix_seconds": [True]}],
)
def test_parse_sources_rejects_other_shapes(data: Any) -> None:
    """Anything without a time axis of integers is an error."""
    with pytest.raises(EcsResponseError):
        parse_sources(data)


# --- EcsClient ------------------------------------------------------------


async def test_client_sends_country_and_postal_code(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """The postal code goes along when given."""
    aioclient_mock.get(SIGNAL_URL, json=signal_answer())
    aioclient_mock.get(SOURCES_URL, json=sources_answer())
    client = EcsClient(async_get_clientsession(hass))

    await client.get_signal("de")
    await client.get_signal("de", "10117")
    sources = await client.get_sources("de")

    urls = [str(call[1]) for call in aioclient_mock.mock_calls]
    assert urls == [
        f"{SIGNAL_URL}?country=de",
        f"{SIGNAL_URL}?country=de&postal_code=10117",
        f"{SOURCES_URL}?country=de",
    ]
    assert sources.intervals


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        ("30", 30.0),
        ("-1", None),
        ("soon", None),
        (None, None),
        ("inf", None),
        ("nan", None),
        ("1e12", 3600.0),
    ],
)
async def test_client_rate_limit(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    header: str | None,
    expected: float | None,
) -> None:
    """HTTP 429 tells how long to wait, when the header says so in seconds."""
    headers = {} if header is None else {"Retry-After": header}
    aioclient_mock.get(SIGNAL_URL, status=429, headers=headers)
    client = EcsClient(async_get_clientsession(hass))
    with pytest.raises(EcsRateLimitError) as err:
        await client.get_signal("de")
    assert err.value.retry_after == expected


@pytest.mark.parametrize(
    ("kwargs", "error"),
    [
        ({"status": 500}, EcsServerError),
        ({"exc": TimeoutError()}, EcsUnavailableError),
        ({"exc": aiohttp.ClientError()}, EcsUnavailableError),
        ({"text": "Internal Server Error"}, EcsResponseError),
    ],
)
async def test_client_errors(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    kwargs: dict[str, Any],
    error: type[Exception],
) -> None:
    """HTTP errors, timeouts and broken answers become client errors."""
    aioclient_mock.get(SOURCES_URL, **kwargs)
    client = EcsClient(async_get_clientsession(hass))
    with pytest.raises(error) as err:
        await client.get_sources("de")
    assert "postal_code" not in str(err.value)


@pytest.mark.parametrize(
    ("kwargs", "error"),
    [
        ({"status": 503}, EcsServerError),
        ({"status": 502}, EcsServerError),
        ({"exc": TimeoutError()}, EcsUnavailableError),
        ({"exc": aiohttp.ClientConnectionError()}, EcsUnavailableError),
        ({"status": 404}, EcsConnectionError),
        ({"status": 429}, EcsRateLimitError),
    ],
)
async def test_client_error_kinds(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    kwargs: dict[str, Any],
    error: type[Exception],
) -> None:
    """HTTP 5xx is an outage at Energy-Charts, timeouts and connection
    errors mean no answer at all, other HTTP errors stay plain."""
    aioclient_mock.get(SIGNAL_URL, **kwargs)
    client = EcsClient(async_get_clientsession(hass))
    with pytest.raises(EcsError) as err:
        await client.get_signal("de")
    assert type(err.value) is error


@pytest.mark.parametrize(
    "kwargs",
    [
        {"json": "the German answer"},
        {"json": {"unexpected": True}},
        {"text": "Internal Server Error"},
        {"status": 500},
        {"status": 429, "headers": {"Retry-After": "30"}},
        {"exc": TimeoutError()},
        # aiohttp names the full URL in some of its errors.
        {"exc": aiohttp.ClientError(f"{SIGNAL_URL}?country=de&postal_code=10117")},
    ],
)
async def test_client_never_names_the_postal_code(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    caplog: pytest.LogCaptureFixture,
    kwargs: dict[str, Any],
) -> None:
    """Neither an error nor the debug log contains the postal code."""
    caplog.set_level(logging.DEBUG)
    if kwargs.get("json") == "the German answer":
        kwargs = {"json": signal_answer()}
    aioclient_mock.get(SIGNAL_URL, **kwargs)
    client = EcsClient(async_get_clientsession(hass))
    try:
        await client.get_signal("de", "10117")
    except EcsError as err:
        assert "10117" not in str(err)
    assert "10117" not in caplog.text
    if "exc" not in kwargs:
        status = kwargs.get("status", 200)
        assert f"de: GET {SIGNAL_URL} answered HTTP {status} in" in caplog.text, (
            caplog.text
        )
        assert "(postal code sent: yes)" in caplog.text


async def test_client_logs_requests_without_a_postal_code(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The debug log says for each request whether a postal code went along."""
    caplog.set_level(logging.DEBUG)
    aioclient_mock.get(SIGNAL_URL, json=signal_answer("at"))
    aioclient_mock.get(SOURCES_URL, json=sources_answer("at"))
    client = EcsClient(async_get_clientsession(hass))
    await client.get_signal("at")
    await client.get_sources("at")
    assert caplog.text.count("(postal code sent: no)") == 2
    assert f"at: GET {SOURCES_URL} answered HTTP 200 in" in caplog.text


# --- prices -----------------------------------------------------------------


def test_parse_price_germany() -> None:
    """Two days of quarter-hour prices with the licence of the zone."""
    prices = parse_price(price_answer())
    assert len(prices.intervals) == 192
    first = prices.intervals[0]
    assert first.start == datetime(2026, 12, 2, 23, 0, tzinfo=UTC)
    assert first.end - first.start == timedelta(minutes=15)
    assert prices.license is not None
    assert "CC BY 4.0" in prices.license
    assert prices.currency == "EUR"
    assert prices.deprecated is False


@pytest.mark.parametrize(
    ("unit", "currency"),
    [("UAH / MWh", "UAH"), ("EUR/MWh", "EUR"), (None, "EUR")],
)
def test_parse_price_reads_the_currency(unit: str | None, currency: str) -> None:
    """The Ukrainian zones answer in UAH; no unit means the documented EUR."""
    data = price_answer()
    if unit is None:
        del data["unit"]
    else:
        data["unit"] = unit
    assert parse_price(data).currency == currency


def test_parse_price_skips_bad_points() -> None:
    """Points without a price or a time are left out; hourly zones work too."""
    prices = parse_price(
        {
            "interval_minutes": 60,
            "license": 5,
            "deprecated": "true",
            "data": [
                {
                    "timestamp": "2026-12-03T00:00:00+01:00",
                    "values": {"day_ahead_price": 80},
                },
                {
                    "timestamp": "2026-12-03T01:00:00+01:00",
                    "values": {"day_ahead_price": None},
                },
                {"timestamp": "nonsense", "values": {"day_ahead_price": 70}},
                {"timestamp": "2026-12-03T02:00:00+01:00"},
                "junk",
            ],
        }
    )
    assert [item.price for item in prices.intervals] == [80.0]
    assert prices.intervals[0].end - prices.intervals[0].start == timedelta(hours=1)
    assert prices.license is None
    assert prices.deprecated is True


@pytest.mark.parametrize(
    "data",
    [
        [],
        {"data": "x"},
        {"data": [], "unit": "EUR / kWh"},
        {"data": [], "unit": "euro"},
        {"data": [], "unit": 5},
    ],
)
def test_parse_price_rejects_other_shapes(data: Any) -> None:
    """Anything but an object with a data list in a known unit is an error."""
    with pytest.raises(EcsResponseError):
        parse_price(data)


async def test_client_asks_for_a_zone_and_two_days(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """The price request names the bidding zone and both days."""
    aioclient_mock.get(PRICE_URL, json=price_answer())
    client = EcsClient(async_get_clientsession(hass))
    prices = await client.get_price("DE-LU", "2026-12-03", "2026-12-04")
    assert str(aioclient_mock.mock_calls[0][1]) == (
        f"{PRICE_URL}?bzn=DE-LU&start=2026-12-03&end=2026-12-04"
    )
    assert prices.intervals

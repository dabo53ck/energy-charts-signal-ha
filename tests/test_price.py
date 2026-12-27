"""Tests for the day-ahead price: fetching, sensors, options and storage."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import UpdateFailed
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed
from pytest_homeassistant.components.diagnostics import get_diagnostics_for_config_entry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker
from pytest_homeassistant.typing import ClientSessionGenerator

from custom_components.energy_charts_signal.api import (
    PRICE_URL,
    SIGNAL_URL,
    SOURCES_URL,
    parse_price,
)
from custom_components.energy_charts_signal.const import (
    CONF_PRICE_ZONE,
    CONF_WINDOW_DURATION,
    DOMAIN,
)
from custom_components.energy_charts_signal.sensor import price_attribution

from .conftest import (
    ENTRY_ID,
    NOW,
    calls,
    make_entry,
    mock_country,
    price_answer,
    setup_entry,
    signal_answer,
)

ZONE = {CONF_PRICE_ZONE: "DE-LU"}


def mock_prices(
    aioclient_mock: AiohttpClientMocker,
    prices: dict[str, Any] | None = None,
    *,
    status: int = 200,
    signal_status: int = 200,
) -> None:
    """Answer signal, sources and prices."""
    if signal_status != 200:
        aioclient_mock.clear_requests()
        aioclient_mock.get(SIGNAL_URL, status=signal_status)
        aioclient_mock.get(SOURCES_URL, status=signal_status)
    else:
        mock_country(aioclient_mock)
    if status != 200:
        aioclient_mock.get(PRICE_URL, status=status)
    else:
        aioclient_mock.get(PRICE_URL, json=price_answer() if prices is None else prices)


def today_only() -> dict[str, Any]:
    """The prices before the next day's auction results are out."""
    data = price_answer()
    data["data"] = [p for p in data["data"] if p["timestamp"].startswith("2026-12-03")]
    return data


async def setup_with(
    hass: HomeAssistant, options: dict[str, Any] | None = None
) -> MockConfigEntry:
    """Set up Germany with the given options."""
    entry = make_entry()
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, options=options or ZONE)
    await setup_entry(hass, entry)
    return entry


def state(hass: HomeAssistant, key: str) -> Any:
    entity_id = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, f"de_{key}")
    assert entity_id is not None, key
    return hass.states.get(entity_id)


async def tick(
    hass: HomeAssistant, frozen: FrozenDateTimeFactory, minutes: int
) -> None:
    frozen.tick(timedelta(minutes=minutes))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def test_price_sensors(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    berlin_time: None,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Price now in EUR/kWh, its forecast and the cheapest times."""
    mock_prices(aioclient_mock)
    await setup_with(hass)
    prices = parse_price(price_answer()).intervals
    now = next(item for item in prices if item.start <= NOW < item.end)

    price = state(hass, "price")
    assert float(price.state) == round(now.price / 1000, 5)
    assert price.attributes["unit_of_measurement"] == "EUR/kWh"
    assert price.attributes["zone"] == "DE-LU"
    assert "CC BY 4.0" in price.attributes["license"]
    assert "SMARD.de" in price.attributes["attribution"]
    assert price.attributes["forecast"][0]["start"] == "2026-12-03T12:00:00+01:00"
    assert len(price.attributes["forecast"]) == 192 - 48

    midnight = datetime(2026, 12, 3, 23, 0, tzinfo=UTC)
    today = min(
        (item for item in prices if NOW < item.start < midnight),
        key=lambda item: item.price,
    )
    cheapest = state(hass, "cheapest_today")
    assert datetime.fromisoformat(cheapest.state) == today.start
    assert cheapest.attributes["price"] == round(today.price / 1000, 5)
    assert cheapest.attributes["window_complete"] is True
    day = state(hass, "cheapest_24h")
    assert day.attributes["window_end"] == "2026-12-04T12:00:00+01:00"
    assert day.attributes["window_complete"] is True

    # The request names the zone and both days.
    assert str(calls(aioclient_mock, PRICE_URL)[0][1]) == (
        f"{PRICE_URL}?bzn=DE-LU&start=2026-12-03&end=2026-12-04"
    )


async def test_no_price_sensors_without_a_zone(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Off by default: no request, no sensors."""
    mock_prices(aioclient_mock)
    await setup_with(hass, {CONF_WINDOW_DURATION: {"hours": 2}})
    assert not calls(aioclient_mock, PRICE_URL)
    registry = er.async_get(hass)
    assert registry.async_get_entity_id("sensor", DOMAIN, "de_price") is None


async def test_zone_of_another_country_counts_as_off(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """A zone that does not belong to the country is ignored."""
    mock_prices(aioclient_mock)
    await setup_with(hass, {CONF_PRICE_ZONE: "NO2"})
    assert not calls(aioclient_mock, PRICE_URL)


async def test_turning_the_price_off_removes_its_sensors(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """The price sensors go away with the option, not stay as leftovers."""
    mock_prices(aioclient_mock)
    entry = await setup_with(hass)
    registry = er.async_get(hass)
    assert registry.async_get_entity_id("sensor", DOMAIN, "de_price") is not None

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_WINDOW_DURATION: {"hours": 2}, CONF_PRICE_ZONE: "off"},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    for key in ("price", "cheapest_today", "cheapest_24h"):
        assert registry.async_get_entity_id("sensor", DOMAIN, f"de_{key}") is None


async def test_prices_are_fetched_hourly(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    berlin_time: None,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """With the next day known, once an hour is enough."""
    mock_prices(aioclient_mock)
    await setup_with(hass)
    assert len(calls(aioclient_mock, PRICE_URL)) == 1
    for _ in range(3):
        await tick(hass, frozen, 15)
    assert len(calls(aioclient_mock, PRICE_URL)) == 1
    await tick(hass, frozen, 15)
    assert len(calls(aioclient_mock, PRICE_URL)) == 2


async def test_next_day_is_asked_for_after_midday(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    berlin_time: None,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """After midday every update asks until the next day's prices are there."""
    mock_prices(aioclient_mock, today_only())
    await setup_with(hass)
    await tick(hass, frozen, 15)
    assert len(calls(aioclient_mock, PRICE_URL)) == 2


async def test_before_midday_hourly_is_enough(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    berlin_time: None,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """In the morning the next day cannot be there yet."""
    frozen.move_to(datetime(2026, 12, 3, 9, 0, tzinfo=UTC))
    mock_prices(aioclient_mock, today_only())
    await setup_with(hass)
    await tick(hass, frozen, 15)
    await tick(hass, frozen, 15)
    assert len(calls(aioclient_mock, PRICE_URL)) == 1


async def test_failed_price_fetch_keeps_the_prices(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    berlin_time: None,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """A failing price request does not fail the update."""
    mock_prices(aioclient_mock)
    entry = await setup_with(hass)
    value = state(hass, "price").state

    mock_prices(aioclient_mock, status=500)
    await tick(hass, frozen, 60)
    assert entry.runtime_data.coordinator.last_update_success
    assert entry.runtime_data.coordinator.data.prices_failed is True
    # The kept prices still give the price of the next hour.
    later = NOW + timedelta(hours=1)
    expected = next(
        item
        for item in parse_price(price_answer()).intervals
        if item.start <= later < item.end
    )
    assert value != STATE_UNAVAILABLE
    assert float(state(hass, "price").state) == round(expected.price / 1000, 5)


async def test_after_a_failure_the_next_try_waits_an_hour(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """A zone without data (HTTP 404) is not asked every 15 minutes."""
    mock_prices(aioclient_mock, status=404)
    await setup_with(hass)
    for _ in range(3):
        await tick(hass, frozen, 15)
    assert len(calls(aioclient_mock, PRICE_URL)) == 1
    await tick(hass, frozen, 15)
    assert len(calls(aioclient_mock, PRICE_URL)) == 2


async def test_west_of_cet_the_next_day_is_found(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """In Lisbon the market day ends at 23:00: hourly once it is there."""
    await hass.config.async_set_time_zone("Europe/Lisbon")
    frozen.move_to(datetime(2026, 12, 3, 13, 0, tzinfo=UTC))
    mock_prices(aioclient_mock)
    await setup_with(hass)
    for _ in range(3):
        await tick(hass, frozen, 15)
    assert len(calls(aioclient_mock, PRICE_URL)) == 1


async def test_after_midnight_without_prices_ahead_it_asks(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    berlin_time: None,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """The next day did not come before midnight: ask again right away."""
    frozen.move_to(datetime(2026, 12, 3, 22, 50, tzinfo=UTC))
    mock_prices(aioclient_mock, today_only())
    await setup_with(hass)
    await tick(hass, frozen, 15)
    assert len(calls(aioclient_mock, PRICE_URL)) == 2


async def test_price_in_the_currency_of_the_zone(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Ukraine is priced in UAH, so the unit is UAH/kWh."""
    prices = price_answer()
    prices["unit"] = "UAH / MWh"
    mock_prices(aioclient_mock, prices)
    await setup_with(hass)
    price = state(hass, "price")
    assert price.attributes["unit_of_measurement"] == "UAH/kWh"


@pytest.mark.parametrize("signal_status", [200, 500])
async def test_prices_of_another_zone_are_dropped(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
    hass_storage: dict[str, Any],
    signal_status: int,
) -> None:
    """Stored prices of the old zone do not stand in for the new one.

    Also while the signal fails and the stored signal is shown.
    """
    mock_prices(aioclient_mock)
    entry = await setup_with(hass)
    frozen.tick(timedelta(seconds=11))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass_storage[f"{DOMAIN}.{ENTRY_ID}"]["data"]["price_zone"] == "DE-LU"
    assert await hass.config_entries.async_unload(entry.entry_id)

    # As after a change of zone: the stored prices belong to another one.
    hass_storage[f"{DOMAIN}.{ENTRY_ID}"]["data"]["price_zone"] = "AT"
    mock_prices(aioclient_mock, status=500, signal_status=signal_status)
    await setup_entry(hass, entry)
    assert state(hass, "price").state == STATE_UNAVAILABLE
    assert entry.runtime_data.coordinator.data.prices == ()


async def test_price_unavailable_without_a_current_price(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """No price for now: unavailable; nothing ahead: cheapest unknown."""
    mock_prices(aioclient_mock, status=500)
    await setup_with(hass)
    assert state(hass, "price").state == STATE_UNAVAILABLE
    assert state(hass, "cheapest_today").state == STATE_UNKNOWN
    assert state(hass, "cheapest_today").attributes["window_complete"] is False


async def test_prices_survive_a_restart(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
    hass_storage: dict[str, Any],
) -> None:
    """The prices are stored with the forecast."""
    mock_prices(aioclient_mock)
    entry = await setup_with(hass)
    frozen.tick(timedelta(seconds=11))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    stored = hass_storage[f"{DOMAIN}.{ENTRY_ID}"]["data"]
    assert len(stored["prices"]) == 192
    assert "CC BY 4.0" in stored["price_license"]

    assert await hass.config_entries.async_unload(entry.entry_id)
    mock_prices(aioclient_mock, status=500)
    await setup_entry(hass, entry)
    assert state(hass, "price").state != STATE_UNAVAILABLE


async def test_deprecated_price_endpoint_raises_a_repair_issue(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """A shutdown announcement of the price endpoint shows up in Repairs."""
    prices = price_answer()
    prices["deprecated"] = True
    mock_prices(aioclient_mock, prices)
    await setup_with(hass)
    assert ir.async_get(hass).async_get_issue(DOMAIN, "price_deprecated")


async def test_options_offer_the_zones_of_the_country(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Germany gets the zone field, a country without zones does not."""
    mock_prices(aioclient_mock)
    entry = await setup_with(hass, {CONF_WINDOW_DURATION: {"hours": 2}})
    result = await hass.config_entries.options.async_init(entry.entry_id)
    fields = {str(key): key for key in result["data_schema"].schema}
    assert CONF_PRICE_ZONE in fields
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_WINDOW_DURATION: {"hours": 2}, **ZONE}
    )
    assert entry.options[CONF_PRICE_ZONE] == "DE-LU"
    await hass.async_block_till_done()

    other = MockConfigEntry(
        domain=DOMAIN,
        title="Energy-Charts United Kingdom",
        unique_id="uk",
        data={"country": "uk"},
        entry_id="01JENERGYCHARTSSIGNALUK00",
    )
    other.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(other.entry_id)
    assert CONF_PRICE_ZONE not in {str(key) for key in result["data_schema"].schema}


async def test_diagnostics_show_the_prices(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
    hass_client: ClientSessionGenerator,
) -> None:
    """Zone, currency, end and licence of the prices are in the download."""
    mock_prices(aioclient_mock)
    entry = await setup_with(hass)
    result = await get_diagnostics_for_config_entry(hass, hass_client, entry)
    assert result["prices"] == {
        "zone": "DE-LU",
        "intervals": 192,
        "currency": "EUR",
        "last_fetch_failed": False,
        "end": "2026-12-04T23:00:00+00:00",
        "license": price_answer()["license"],
    }


async def test_prices_do_not_need_the_signal_forecast(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    berlin_time: None,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Energy-Charts skipped the next day of the signal: prices still show."""
    frozen.move_to(datetime(2026, 12, 4, 1, 0, tzinfo=UTC))
    mock_prices(aioclient_mock)
    await setup_with(hass)
    registry = er.async_get(hass)
    share = registry.async_get_entity_id("sensor", DOMAIN, "de_share")
    assert share is not None
    assert hass.states.get(share).state == STATE_UNAVAILABLE
    assert state(hass, "price").state != STATE_UNAVAILABLE
    assert state(hass, "cheapest_today").state != STATE_UNAVAILABLE


@pytest.mark.parametrize(
    ("license_text", "expected"),
    [
        (
            "CC BY 4.0 (creativecommons.org/licenses/by/4.0) from "
            "Bundesnetzagentur | SMARD.de",
            "Data: energy-charts.info (Fraunhofer ISE), "
            "Bundesnetzagentur | SMARD.de, CC BY 4.0",
        ),
        ("CC BY 4.0", "Data: energy-charts.info (Fraunhofer ISE), CC BY 4.0"),
        (
            "The data provided herein is for private and internal use only.",
            "Data: energy-charts.info (Fraunhofer ISE), "
            "for private and internal use only",
        ),
        (None, "Data: energy-charts.info (Fraunhofer ISE)"),
    ],
)
def test_price_attribution(license_text: str | None, expected: str) -> None:
    """The credit line follows the licence of the zone."""
    assert price_attribution(license_text) == expected


async def test_zones_carry_a_place_name(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
) -> None:
    """NO1 to NO5 say where they are; off is translated by the frontend."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Energy-Charts Norway",
        unique_id="no",
        data={"country": "no"},
        entry_id="01JENERGYCHARTSSIGNALNO00",
    )
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    fields = {str(key): value for key, value in result["data_schema"].schema.items()}
    config = fields[CONF_PRICE_ZONE].config
    assert config["translation_key"] == CONF_PRICE_ZONE
    assert config["options"][:3] == [
        {"value": "off", "label": "off"},
        {"value": "NO1", "label": "NO1 (Oslo)"},
        {"value": "NO2", "label": "NO2 (Kristiansand)"},
    ]


async def test_prices_go_on_while_the_signal_fails(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    berlin_time: None,
    aioclient_mock: AiohttpClientMocker,
    hass_storage: dict[str, Any],
) -> None:
    """No signal for now: the prices are still fetched and shown."""
    mock_prices(aioclient_mock)
    entry = await setup_with(hass)
    share = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, "de_share")
    assert share is not None

    # After midnight the signal of the day before has ended and its
    # endpoint fails; the prices of the new day are there.
    mock_prices(aioclient_mock, signal_status=500)
    frozen.move_to(datetime(2026, 12, 4, 1, 0, tzinfo=UTC))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data.coordinator
    assert coordinator.last_update_success
    # No signal is shown, so not "the previous forecast".
    assert not coordinator.using_previous_forecast
    assert len(calls(aioclient_mock, PRICE_URL)) == 1
    assert hass.states.get(share).state == STATE_UNAVAILABLE
    assert state(hass, "price").state != STATE_UNAVAILABLE

    # Stored with the new prices; a second failure only logs at debug.
    frozen.tick(timedelta(seconds=11))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass_storage[f"{DOMAIN}.{ENTRY_ID}"]["data"]["price_zone"] == "DE-LU"
    await tick(hass, frozen, 15)
    assert coordinator.last_update_success


async def test_signal_and_prices_failing_fails_the_update(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Nothing covers now: setup is retried later."""
    mock_prices(aioclient_mock, status=500, signal_status=500)
    entry = make_entry()
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, options=ZONE)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_price_repair_goes_when_no_entry_uses_the_price(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Turning the price off removes its repair, unless another entry uses it."""
    prices = price_answer()
    prices["deprecated"] = True
    mock_prices(aioclient_mock, prices)
    germany = await setup_with(hass)
    austria = MockConfigEntry(
        domain=DOMAIN,
        title="Energy-Charts Austria",
        unique_id="at",
        data={"country": "at"},
        options={CONF_PRICE_ZONE: "AT"},
        entry_id="01JENERGYCHARTSSIGNALAT00",
    )
    await setup_entry(hass, austria)
    issues = ir.async_get(hass)
    assert issues.async_get_issue(DOMAIN, "price_deprecated")

    hass.config_entries.async_update_entry(germany, options={})
    assert await hass.config_entries.async_reload(germany.entry_id)
    await hass.async_block_till_done()
    assert issues.async_get_issue(DOMAIN, "price_deprecated")

    hass.config_entries.async_update_entry(austria, options={})
    assert await hass.config_entries.async_reload(austria.entry_id)
    await hass.async_block_till_done()
    assert issues.async_get_issue(DOMAIN, "price_deprecated") is None


async def test_rate_limited_signal_while_prices_show(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    berlin_time: None,
    aioclient_mock: AiohttpClientMocker,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """HTTP 429 on the signal: the prices still show, and say so in the log."""
    mock_prices(aioclient_mock)
    await setup_with(hass)
    aioclient_mock.clear_requests()
    aioclient_mock.get(SIGNAL_URL, status=429, headers={"Retry-After": "60"})
    aioclient_mock.get(SOURCES_URL, status=429)
    aioclient_mock.get(PRICE_URL, json=price_answer())
    frozen.move_to(datetime(2026, 12, 4, 1, 0, tzinfo=UTC))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert "only the day-ahead price covers the current interval" in caplog.text
    assert state(hass, "price").state != STATE_UNAVAILABLE


async def test_retry_after_while_nothing_covers_now(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Nothing to show: the update fails and says how long to wait."""
    mock_prices(aioclient_mock)
    entry = await setup_with(hass)
    aioclient_mock.clear_requests()
    aioclient_mock.get(SIGNAL_URL, status=429, headers={"Retry-After": "1800"})
    aioclient_mock.get(PRICE_URL, status=404)
    frozen.move_to(datetime(2026, 12, 5, 0, 0, tzinfo=UTC))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data.coordinator
    assert not coordinator.last_update_success
    assert isinstance(coordinator.last_exception, UpdateFailed)
    assert coordinator.last_exception.retry_after == 1800


async def test_stale_signal_does_not_count_as_recovered(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Only old signal data: no "Updates work again" between the failures."""
    mock_prices(aioclient_mock)
    await setup_with(hass)
    stale = price_answer()
    for point in stale["data"]:
        point["timestamp"] = point["timestamp"].replace("2026-12-0", "2026-12-1")
    mock_prices(aioclient_mock, stale)
    frozen.move_to(datetime(2026, 12, 13, 1, 0, tzinfo=UTC))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    await tick(hass, frozen, 15)
    assert "only the day-ahead price covers the current interval" in caplog.text
    assert "Updates work again" not in caplog.text


async def test_price_back_off_outlasts_a_failed_update(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Signal and prices fail after both ended: still one price try an hour."""
    mock_prices(aioclient_mock)
    entry = await setup_with(hass)
    mock_prices(aioclient_mock, status=404, signal_status=500)
    frozen.move_to(datetime(2026, 12, 5, 0, 0, tzinfo=UTC))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert not entry.runtime_data.coordinator.last_update_success
    for _ in range(3):
        await tick(hass, frozen, 15)
    assert len(calls(aioclient_mock, PRICE_URL)) == 1
    await tick(hass, frozen, 15)
    assert len(calls(aioclient_mock, PRICE_URL)) == 2


async def test_an_empty_price_answer_waits_an_hour(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """A zone that answers without prices is not asked every 15 minutes."""
    prices = price_answer()
    prices["data"] = []
    mock_prices(aioclient_mock, prices)
    await setup_with(hass)
    for _ in range(3):
        await tick(hass, frozen, 15)
    assert len(calls(aioclient_mock, PRICE_URL)) == 1


async def test_removing_the_last_entry_removes_its_repairs(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Repairs that no entry needs any more go with the entry."""
    signal = signal_answer()
    signal["deprecated"] = True
    prices = price_answer()
    prices["deprecated"] = True
    mock_country(aioclient_mock, signal)
    aioclient_mock.get(PRICE_URL, json=prices)
    entry = await setup_with(hass)
    issues = ir.async_get(hass)
    assert issues.async_get_issue(DOMAIN, "price_deprecated")
    assert issues.async_get_issue(DOMAIN, "signal_deprecated")

    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert issues.async_get_issue(DOMAIN, "price_deprecated") is None
    assert issues.async_get_issue(DOMAIN, "signal_deprecated") is None


async def test_removing_one_of_two_entries_keeps_shared_repairs(
    hass: HomeAssistant,
    frozen: FrozenDateTimeFactory,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Another entry still uses the signal and the price."""
    signal = signal_answer()
    signal["deprecated"] = True
    prices = price_answer()
    prices["deprecated"] = True
    mock_country(aioclient_mock, signal)
    aioclient_mock.get(PRICE_URL, json=prices)
    entry = await setup_with(hass)
    austria = MockConfigEntry(
        domain=DOMAIN,
        title="Energy-Charts Austria",
        unique_id="at",
        data={"country": "at"},
        options={CONF_PRICE_ZONE: "AT"},
        entry_id="01JENERGYCHARTSSIGNALAT00",
    )
    await setup_entry(hass, austria)
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    issues = ir.async_get(hass)
    assert issues.async_get_issue(DOMAIN, "price_deprecated")
    assert issues.async_get_issue(DOMAIN, "signal_deprecated")

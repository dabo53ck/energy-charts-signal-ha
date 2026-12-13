"""Tests for finding the greenest window of a given length."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from custom_components.energy_charts_signal.api import Interval
from custom_components.energy_charts_signal.const import CONF_WINDOW_DURATION
from custom_components.energy_charts_signal.window import (
    Window,
    best_window,
    option_duration,
    to_duration,
)

START = datetime(2026, 12, 3, 0, 0, tzinfo=UTC)


def intervals(
    shares: list[float], minutes: int = 15, start: datetime = START
) -> tuple[Interval, ...]:
    """Back-to-back intervals with the given shares."""
    step = timedelta(minutes=minutes)
    return tuple(
        Interval(start=start + i * step, end=start + (i + 1) * step, share=s, signal=1)
        for i, s in enumerate(shares)
    )


def test_prefers_a_high_plateau_over_a_single_peak() -> None:
    """One very green quarter hour loses against a long green stretch."""
    data = intervals([10, 100, 10, 10, 60, 70, 70, 60, 10])
    window = best_window(data, first_start=START, duration=timedelta(hours=1))
    assert window == Window(
        start=START + timedelta(minutes=60),
        end=START + timedelta(minutes=120),
        share=65.0,
    )


def test_average_is_weighted_by_time() -> None:
    """90 minutes over hourly intervals count the second hour half."""
    data = intervals([20, 80, 50, 10], minutes=60)
    window = best_window(data, first_start=START, duration=timedelta(minutes=90))
    assert window is not None
    assert window.start == START + timedelta(hours=1)
    assert window.end == START + timedelta(hours=2, minutes=30)
    # (80 * 60 + 50 * 30) / 90
    assert window.share == 70.0


def test_window_must_fit_into_the_forecast() -> None:
    """Too little forecast left: no window."""
    data = intervals([50, 60, 70])
    assert best_window(data, first_start=START, duration=timedelta(hours=1)) is None


def test_whole_forecast_is_one_window() -> None:
    """A window as long as the forecast fits exactly."""
    data = intervals([50, 60, 70, 80])
    window = best_window(data, first_start=START, duration=timedelta(hours=1))
    assert window == Window(start=START, end=START + timedelta(hours=1), share=65.0)


def test_a_gap_breaks_a_window() -> None:
    """Missing intervals in between are not bridged."""
    data = intervals([90, 90]) + intervals(
        [90, 90, 20, 20], start=START + timedelta(hours=1)
    )
    window = best_window(data, first_start=START, duration=timedelta(hours=1))
    assert window is not None
    assert window.start == START + timedelta(hours=1)
    assert window.share == 55.0


def test_first_start_and_latest_start() -> None:
    """Windows start no earlier than first_start and before latest_start."""
    data = intervals([90, 90, 90, 90, 10, 10, 10, 10, 50, 50, 50, 50])
    window = best_window(
        data,
        first_start=START + timedelta(minutes=15),
        latest_start=START + timedelta(minutes=45),
        duration=timedelta(hours=1),
    )
    assert window is not None
    assert window.start == START + timedelta(minutes=15)
    assert window.share == 70.0


def test_end_before_limits_the_end() -> None:
    """The whole window has to end by end_before."""
    data = intervals([10, 10, 10, 10, 90, 90, 90, 90])
    window = best_window(
        data,
        first_start=START,
        duration=timedelta(hours=1),
        end_before=START + timedelta(minutes=105),
    )
    assert window is not None
    assert window.start == START + timedelta(minutes=45)
    assert window.end == START + timedelta(minutes=105)


def test_equal_windows_keep_the_earliest() -> None:
    """Of two equally green windows the earlier one wins."""
    data = intervals([70, 70, 10, 70, 70])
    window = best_window(data, first_start=START, duration=timedelta(minutes=30))
    assert window is not None
    assert window.start == START


def test_no_intervals() -> None:
    """An empty forecast has no window."""
    assert best_window((), first_start=START, duration=timedelta(hours=1)) is None


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ({"hours": 1, "minutes": 30}, timedelta(minutes=90)),
        ({"hours": "x"}, None),
        ({"minutes": None}, None),
        ("02:00:00", None),
        (None, None),
    ],
)
def test_to_duration(value: object, expected: timedelta | None) -> None:
    """Duration selector values; anything else is no duration."""
    assert to_duration(value) == expected


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        ({}, timedelta(hours=2)),
        ({CONF_WINDOW_DURATION: {"minutes": 45}}, timedelta(minutes=45)),
        ({CONF_WINDOW_DURATION: {"minutes": 50}}, timedelta(hours=2)),
        ({CONF_WINDOW_DURATION: {"hours": 13}}, timedelta(hours=2)),
        ({CONF_WINDOW_DURATION: "junk"}, timedelta(hours=2)),
    ],
)
def test_option_duration(options: dict[str, object], expected: timedelta) -> None:
    """Odd stored lengths fall back to the default of 2 hours."""
    assert option_duration(options) == expected

"""The greenest window: the stretch of a given length with the highest share."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from homeassistant.util import dt as dt_util

from .api import Interval
from .const import (
    CONF_WINDOW_DURATION,
    DEFAULT_WINDOW_DURATION,
    MAX_WINDOW_DURATION,
    WINDOW_STEP,
)


def end_of_next_24h(now: datetime) -> datetime:
    """24 hours after the start of the current quarter hour.

    Counted from the quarter hour, not from the second: the end then stays
    the same between two changes of the values, and reads as a clock time.
    """
    start = now.replace(minute=now.minute - now.minute % 15, second=0, microsecond=0)
    return dt_util.as_local(start + timedelta(hours=24))


def to_duration(value: Any) -> timedelta | None:
    """A duration selector value ({"hours": .., "minutes": ..}) as a timedelta."""
    if not isinstance(value, Mapping):
        return None
    try:
        return timedelta(
            days=float(value.get("days", 0)),
            hours=float(value.get("hours", 0)),
            minutes=float(value.get("minutes", 0)),
            seconds=float(value.get("seconds", 0)),
        )
    except TypeError, ValueError:
        return None


def from_duration(value: timedelta) -> dict[str, int]:
    """A timedelta as a duration selector value."""
    minutes = int(value.total_seconds()) // 60
    return {"hours": minutes // 60, "minutes": minutes % 60, "seconds": 0}


def valid_duration(value: timedelta) -> bool:
    """Whole quarter hours from 15 minutes to 12 hours."""
    return (
        WINDOW_STEP <= value <= MAX_WINDOW_DURATION
        and value.total_seconds() % WINDOW_STEP.total_seconds() == 0
    )


def option_duration(options: Mapping[str, Any]) -> timedelta:
    """The window length from the entry options, or the default."""
    value = to_duration(options.get(CONF_WINDOW_DURATION))
    if value is None or not valid_duration(value):
        return DEFAULT_WINDOW_DURATION
    return value


@dataclass(frozen=True, slots=True)
class Window:
    """A stretch of the forecast and its average renewable share."""

    start: datetime
    end: datetime
    # Average over the window, weighted by time, rounded like the API values.
    share: float

    def contains(self, when: datetime) -> bool:
        """True while ``when`` lies inside the window."""
        return self.start <= when < self.end


def _average(
    intervals: tuple[Interval, ...], first: int, end: datetime
) -> float | None:
    """Time-weighted share from intervals[first] up to ``end``.

    None when the intervals do not cover that stretch without a gap.
    """
    start = intervals[first].start
    time = start
    total = 0.0
    for item in intervals[first:]:
        if item.start != time:
            return None
        part = min(item.end, end) - time
        total += item.share * part.total_seconds()
        time = item.end
        if time >= end:
            return total / (end - start).total_seconds()
    return None


def best_window(
    intervals: tuple[Interval, ...],
    *,
    first_start: datetime,
    duration: timedelta,
    latest_start: datetime | None = None,
    end_before: datetime | None = None,
) -> Window | None:
    """The window of ``duration`` with the highest average share.

    Windows start at the start of an interval, no earlier than
    ``first_start`` and before ``latest_start``, and end by ``end_before``.
    They have to lie inside the forecast; of equal windows the earliest wins.
    """
    best: Window | None = None
    for index, item in enumerate(intervals):
        if item.start < first_start:
            continue
        if latest_start is not None and item.start >= latest_start:
            break
        end = item.start + duration
        if end_before is not None and end > end_before:
            break
        average = _average(intervals, index, end)
        if average is None:
            continue
        share = round(average, 1)
        if best is None or share > best.share:
            best = Window(start=item.start, end=end, share=share)
    return best

"""Business-day calendars, conventions and month arithmetic."""
from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from enum import Enum


class BusinessDayConvention(str, Enum):
    NONE = "NONE"
    FOLLOWING = "FOLLOWING"
    MODIFIED_FOLLOWING = "MODIFIED_FOLLOWING"
    PRECEDING = "PRECEDING"


@dataclass(frozen=True)
class Calendar:
    holidays: frozenset = frozenset()
    weekend: tuple = (5, 6)  # Sat, Sun

    def is_business_day(self, d: date) -> bool:
        return d.weekday() not in self.weekend and d not in self.holidays

    def adjust(self, d: date, conv: BusinessDayConvention) -> date:
        if conv is BusinessDayConvention.NONE or self.is_business_day(d):
            return d
        if conv is BusinessDayConvention.PRECEDING:
            return self._roll(d, -1)
        fwd = self._roll(d, +1)
        if conv is BusinessDayConvention.MODIFIED_FOLLOWING and fwd.month != d.month:
            return self._roll(d, -1)
        return fwd

    def _roll(self, d: date, step: int) -> date:
        while not self.is_business_day(d):
            d += timedelta(days=step)
        return d


def days_in_month(y: int, m: int) -> int:
    return calendar.monthrange(y, m)[1]


def add_months(d: date, n: int, anchor_day: int | None = None) -> date:
    """Shift by n months, clamping to month length. anchor_day avoids drift."""
    y, m0 = divmod(d.year * 12 + d.month - 1 + n, 12)
    m = m0 + 1
    return date(y, m, min(anchor_day or d.day, days_in_month(y, m)))


def is_month_end(d: date) -> bool:
    return d.day == days_in_month(d.year, d.month)

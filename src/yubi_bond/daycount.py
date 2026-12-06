"""Day-count conventions (ISDA 2006 definitions + Excel/SIA bond-basis rules)."""
from __future__ import annotations

import calendar
from datetime import date
from decimal import Decimal
from enum import Enum


class DayCount(str, Enum):
    THIRTY_360_US = "30/360"
    THIRTY_E_360 = "30E/360"
    ACT_360 = "ACT/360"
    ACT_365F = "ACT/365F"
    ACT_ACT_ISDA = "ACT/ACT ISDA"
    ACT_ACT_ICMA = "ACT/ACT ICMA"

    @property
    def is_30_360(self) -> bool:
        return self in (DayCount.THIRTY_360_US, DayCount.THIRTY_E_360)


def _last_day_of_feb(d: date) -> bool:
    return d.month == 2 and d.day == calendar.monthrange(d.year, 2)[1]


def days_30_360(d1: date, d2: date, dc: DayCount = DayCount.THIRTY_360_US) -> int:
    dd1, dd2 = d1.day, d2.day
    if dc is DayCount.THIRTY_360_US:  # NASD / "Bond Basis" incl. Feb-EOM rules
        if _last_day_of_feb(d1) and _last_day_of_feb(d2):
            dd2 = 30
        if _last_day_of_feb(d1):
            dd1 = 30
        if dd2 == 31 and dd1 >= 30:
            dd2 = 30
        if dd1 == 31:
            dd1 = 30
    else:  # 30E/360 (Eurobond)
        dd1, dd2 = min(dd1, 30), min(dd2, 30)
    return 360 * (d2.year - d1.year) + 30 * (d2.month - d1.month) + (dd2 - dd1)


def actual_days(d1: date, d2: date) -> int:
    return (d2 - d1).days


def accrual_days(dc: DayCount, d1: date, d2: date) -> int:
    """'A' in the SIA formulas: days elapsed under the convention."""
    if d2 < d1:
        raise ValueError("end before start")
    return days_30_360(d1, d2, dc) if dc.is_30_360 else actual_days(d1, d2)


def period_length(dc: DayCount, freq: int, ps: date, pe: date) -> Decimal:
    """'E' in the SIA formulas: days in the (notional regular) coupon period."""
    if dc.is_30_360 or dc is DayCount.ACT_360:
        return Decimal(360) / freq
    if dc is DayCount.ACT_365F:
        return Decimal(365) / freq
    return Decimal(actual_days(ps, pe))  # ACT/ACT variants: actual period length


def _is_leap(y: int) -> bool:
    return calendar.isleap(y)


def year_fraction(dc: DayCount, d1: date, d2: date, *, ref_start: date | None = None,
                  ref_end: date | None = None, freq: int | None = None) -> Decimal:
    if d2 < d1:
        raise ValueError("end before start")
    if d1 == d2:
        return Decimal(0)
    if dc.is_30_360:
        return Decimal(days_30_360(d1, d2, dc)) / 360
    if dc is DayCount.ACT_360:
        return Decimal(actual_days(d1, d2)) / 360
    if dc is DayCount.ACT_365F:
        return Decimal(actual_days(d1, d2)) / 365
    if dc is DayCount.ACT_ACT_ISDA:
        y1, y2 = d1.year, d2.year
        dy = lambda y: Decimal(366 if _is_leap(y) else 365)  # noqa: E731
        if y1 == y2:
            return Decimal(actual_days(d1, d2)) / dy(y1)
        return (Decimal(actual_days(d1, date(y1 + 1, 1, 1))) / dy(y1)
                + Decimal(y2 - y1 - 1)
                + Decimal(actual_days(date(y2, 1, 1), d2)) / dy(y2))
    # ACT/ACT ICMA: needs the reference coupon period and frequency
    if ref_start is None or ref_end is None or not freq:
        raise ValueError("ACT/ACT ICMA requires ref_start, ref_end, freq")
    return Decimal(actual_days(d1, d2)) / (Decimal(freq) * actual_days(ref_start, ref_end))

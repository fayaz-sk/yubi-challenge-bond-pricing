"""Cash-flow schedule generation: backward from maturity, EOM rule, short-first stubs."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import lru_cache

from .calendars import add_months, is_month_end
from .daycount import accrual_days, period_length
from .instrument import TermSheet
from .numeric import precise


@dataclass(frozen=True)
class Period:
    notional_start: date   # regular (unadjusted) period start
    start: date            # accrual start (== issue_date for a short first stub)
    end: date              # unadjusted coupon date
    pay_date: date         # business-day-adjusted payment date
    coupon_fraction: Decimal  # 1 for regular periods; pro-rated for a stub
    is_stub: bool


def regular_dates(ts: TermSheet) -> list[date]:
    """Unadjusted coupon grid anchored on maturity, extended back to <= issue."""
    step = 12 // ts.frequency
    anchor = 31 if (ts.eom and is_month_end(ts.maturity_date)) else ts.maturity_date.day
    dates, k = [ts.maturity_date], 1
    while True:
        d = add_months(ts.maturity_date, -step * k, anchor)
        dates.append(d)
        if d <= ts.issue_date:
            break
        k += 1
    return sorted(dates)


@lru_cache(maxsize=8192)
@precise
def build_schedule(ts: TermSheet) -> tuple[Period, ...]:
    grid = regular_dates(ts)
    cal, out = ts.calendar, []
    for s, e in zip(grid, grid[1:]):
        start = max(s, ts.issue_date)
        stub = start != s
        frac = Decimal(1)
        if stub:
            frac = (Decimal(accrual_days(ts.day_count, start, e))
                    / period_length(ts.day_count, ts.frequency, s, e))
        out.append(Period(s, start, e, cal.adjust(e, ts.bdc), frac, stub))
    return tuple(out)

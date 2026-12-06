from datetime import date
from decimal import Decimal as D

import pytest

from yubi_bond.calendars import BusinessDayConvention as B, Calendar, add_months
from yubi_bond.daycount import DayCount as DC, days_30_360, year_fraction


def test_isda_actact_reference_example():
    # ISDA: 1 Nov 2003 -> 1 May 2004 = 61/365 + 121/366
    yf = year_fraction(DC.ACT_ACT_ISDA, date(2003, 11, 1), date(2004, 5, 1))
    assert abs(yf - (D(61) / 365 + D(121) / 366)) < D("1e-30")
    assert round(yf, 6) == D("0.497724")


def test_30_360_us_feb_eom_rules():
    assert days_30_360(date(2007, 2, 28), date(2007, 8, 31), DC.THIRTY_360_US) == 180
    assert days_30_360(date(2008, 2, 29), date(2008, 8, 31), DC.THIRTY_360_US) == 180
    assert days_30_360(date(2007, 1, 31), date(2007, 3, 31), DC.THIRTY_360_US) == 60
    assert days_30_360(date(2007, 1, 15), date(2007, 1, 30), DC.THIRTY_E_360) == 15


def test_simple_fractions():
    assert year_fraction(DC.ACT_360, date(2026, 1, 1), date(2026, 7, 1)) == D(181) / 360
    assert year_fraction(DC.ACT_365F, date(2028, 1, 1), date(2029, 1, 1)) == D(366) / 365


def test_icma_requires_reference_period():
    with pytest.raises(ValueError):
        year_fraction(DC.ACT_ACT_ICMA, date(2026, 1, 1), date(2026, 2, 1))
    yf = year_fraction(DC.ACT_ACT_ICMA, date(2026, 5, 15), date(2026, 11, 15),
                       ref_start=date(2026, 5, 15), ref_end=date(2026, 11, 15), freq=2)
    assert yf == D("0.5")


def test_end_before_start_rejected():
    with pytest.raises(ValueError):
        year_fraction(DC.ACT_360, date(2026, 2, 1), date(2026, 1, 1))


def test_modified_following_stays_in_month():
    cal = Calendar()
    sun = date(2026, 5, 31)
    assert sun.weekday() == 6
    assert cal.adjust(sun, B.FOLLOWING) == date(2026, 6, 1)
    assert cal.adjust(sun, B.MODIFIED_FOLLOWING) == date(2026, 5, 29)
    assert cal.adjust(sun, B.PRECEDING) == date(2026, 5, 29)
    assert cal.adjust(sun, B.NONE) == sun


def test_holiday_roll_chain():
    cal = Calendar(holidays=frozenset({date(2026, 12, 25), date(2026, 12, 28)}))
    assert cal.adjust(date(2026, 12, 25), B.FOLLOWING) == date(2026, 12, 29)


def test_add_months_clamps_without_drift():
    assert add_months(date(2028, 8, 31), -6, 31) == date(2028, 2, 29)
    assert add_months(date(2028, 8, 31), -18, 31) == date(2027, 2, 28)

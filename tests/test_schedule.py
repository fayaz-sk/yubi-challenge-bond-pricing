from datetime import date
from decimal import Decimal as D

from yubi_bond.instrument import TermSheet
from yubi_bond.schedule import build_schedule, regular_dates


def test_backward_generation_and_eom_leap():
    ts = TermSheet(date(2025, 2, 28), date(2030, 2, 28), D("0.06"), 2)
    g = regular_dates(ts)
    assert g[0] == date(2025, 2, 28) and g[-1] == date(2030, 2, 28)
    assert date(2028, 2, 29) in g and date(2027, 8, 31) in g  # EOM roll incl. leap day
    assert all(b > a for a, b in zip(g, g[1:]))


def test_no_eom_keeps_day():
    ts = TermSheet(date(2025, 2, 28), date(2030, 2, 28), D("0.06"), 2, eom=False)
    assert date(2027, 8, 28) in regular_dates(ts)


def test_short_first_stub_prorated():
    ts = TermSheet(date(2026, 10, 10), date(2031, 6, 30), D("0.08"), 2)
    p = build_schedule(ts)
    assert p[0].is_stub and p[0].start == date(2026, 10, 10)
    assert 0 < p[0].coupon_fraction < 1
    assert all(not q.is_stub and q.coupon_fraction == 1 for q in p[1:])


def test_regular_schedule_has_no_stub_and_contiguous_periods():
    ts = TermSheet(date(2020, 3, 15), date(2030, 3, 15), D("0.05"), 4)
    p = build_schedule(ts)
    assert len(p) == 40 and not any(q.is_stub for q in p)
    assert all(a.end == b.start for a, b in zip(p, p[1:]))


def test_payment_dates_are_business_days():
    ts = TermSheet(date(2020, 3, 15), date(2030, 3, 15), D("0.05"), 2,
                   holidays=frozenset({date(2026, 3, 16)}))
    cal = ts.calendar
    assert all(cal.is_business_day(q.pay_date) for q in build_schedule(ts))

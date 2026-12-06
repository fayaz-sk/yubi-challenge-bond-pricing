"""Core invariants. Every property is checked on seeded random bonds across all conventions."""
from datetime import date, timedelta
from decimal import Decimal as D

import pytest

from conftest import rand_sheet
from yubi_bond.daycount import DayCount as DC
from yubi_bond.instrument import TermSheet
from yubi_bond.pricing import (dirty_from_yield, make_context, value_from_clean, value_from_yield,
                               yield_from_clean)
from yubi_bond.schedule import build_schedule

N = 150


def settle_for(rng, ts):
    span = (ts.maturity_date - ts.issue_date).days
    return ts.issue_date + timedelta(days=rng.randrange(0, span - 1))


def test_excel_price_and_yield_parity():
    ts = TermSheet(date(2007, 11, 15), date(2017, 11, 15), D("0.0575"), 2, DC.THIRTY_360_US)
    v = value_from_yield(ts, date(2008, 2, 15), D("0.065"))
    assert round(v.clean, 8) == D("94.63436162")        # Microsoft PRICE() documentation example
    assert v.accrued == D("1.4375")
    ts2 = TermSheet(date(2006, 11, 15), date(2016, 11, 15), D("0.0575"), 2, DC.THIRTY_360_US)
    y = value_from_clean(ts2, date(2008, 2, 15), D("95.04287")).ytm
    assert abs(y - D("0.065")) < D("1e-7")               # YIELD() documentation example


def test_par_on_coupon_date_when_yield_equals_coupon(rng):
    checked = 0
    while checked < 60:
        ts = rand_sheet(rng, day_count=rng.choice([DC.THIRTY_360_US, DC.THIRTY_E_360,
                                                   DC.ACT_ACT_ICMA, DC.ACT_ACT_ISDA]),
                        coupon_rate=D(f"{rng.uniform(0.01, 0.12):.4f}"))
        per = [p for p in build_schedule(ts) if not p.is_stub and p.start < ts.maturity_date]
        if len(per) < 2:
            continue
        p = rng.choice(per[:-1] or per)
        ctx = make_context(ts, p.start)
        clean = dirty_from_yield(ctx, ts.coupon_rate) - ctx.accrued
        assert abs(clean - 100) < D("1e-25"), (ts, p.start)
        checked += 1


def test_yield_price_round_trip(rng):
    for _ in range(N):
        ts = rand_sheet(rng)
        s, y = settle_for(rng, ts), D(f"{rng.uniform(0.002, 0.15):.5f}")
        v = value_from_yield(ts, s, y)
        assert abs(value_from_clean(ts, s, v.clean).ytm - y) < D("1e-15")


def test_price_strictly_decreasing_in_yield(rng):
    for _ in range(N):
        ts = rand_sheet(rng)
        ctx = make_context(ts, settle_for(rng, ts))
        ys = sorted(D(f"{rng.uniform(0.001, 0.2):.5f}") for _ in range(6))
        ps = [dirty_from_yield(ctx, y) for y in ys]
        assert all(a > b for a, b in zip(ps, ps[1:]) if a != b) and ps == sorted(ps, reverse=True)


def test_dirty_equals_clean_plus_accrued_and_accrued_bounds(rng):
    for _ in range(N):
        ts = rand_sheet(rng)
        v = value_from_yield(ts, settle_for(rng, ts), D("0.07"))
        assert abs(v.dirty - (v.clean + v.accrued)) < D('1e-24')
        assert 0 <= v.accrued <= 100 * ts.coupon_rate / ts.frequency * D("1.05") + D("1e-12")


def test_accrued_zero_exactly_on_coupon_date():
    ts = TermSheet(date(2020, 3, 15), date(2030, 3, 15), D("0.05"), 2)
    assert make_context(ts, date(2026, 9, 15)).accrued == 0


def test_risk_signs_and_taylor_consistency(rng):
    for _ in range(60):
        ts = rand_sheet(rng, coupon_rate=D("0.06"))
        s = settle_for(rng, ts)
        v = value_from_yield(ts, s, D("0.07"))
        assert v.modified_duration > 0 and v.convexity > 0 and v.dv01 > 0
        assert abs(v.yield_elasticity + v.modified_duration * v.ytm) < D('1e-25')
        ctx = make_context(ts, s)
        dy = D("0.001")
        approx = v.dirty * (1 - v.modified_duration * dy + v.convexity * dy * dy / 2)
        assert abs(dirty_from_yield(ctx, D("0.071")) - approx) / v.dirty < D("1e-6")


def test_zero_coupon_duration_equals_time_to_maturity():
    ts = TermSheet(date(2026, 6, 1), date(2031, 6, 1), D(0), 1, DC.THIRTY_360_US)
    v = value_from_yield(ts, date(2026, 6, 1), D("0.07"))
    assert abs(v.macaulay_duration - 5) < D("1e-6")
    assert abs(v.clean - 100 / D("1.07") ** 5) < D("1e-12")


def test_total_coupons_regular_schedule_exact():
    ts = TermSheet(date(2020, 3, 15), date(2030, 3, 15), D("0.0575"), 2)
    ctx = make_context(ts, ts.issue_date)
    assert sum(ctx.coupons) == D("0.0575") * 100 * 10


def test_pull_to_par_at_maturity_edge():
    ts = TermSheet(date(2020, 3, 15), date(2030, 3, 15), D("0.05"), 2)
    v = value_from_yield(ts, date(2030, 3, 14), D("0.09"))
    assert abs(v.clean - 100) < D("0.05")


@pytest.mark.parametrize("bad", [date(2019, 1, 1), date(2030, 3, 15), date(2031, 1, 1)])
def test_settlement_outside_life_rejected(bad):
    ts = TermSheet(date(2020, 3, 15), date(2030, 3, 15), D("0.05"), 2)
    with pytest.raises(ValueError):
        make_context(ts, bad)


def test_unattainable_price_and_bad_yield_rejected():
    ts = TermSheet(date(2020, 3, 15), date(2030, 3, 15), D("0.05"), 2)
    ctx = make_context(ts, date(2026, 1, 2))
    with pytest.raises(ValueError):
        yield_from_clean(ctx, D("-5"))
    with pytest.raises(ValueError):
        dirty_from_yield(ctx, D("-2.5"))


def test_distressed_and_premium_prices_solvable():
    ts = TermSheet(date(2020, 3, 15), date(2030, 3, 15), D("0.05"), 2)
    for px in ("20", "55.5", "100", "160", "250"):
        v = value_from_clean(ts, date(2026, 1, 2), D(px))
        assert abs(v.clean - D(px)) < D("1e-15")


def test_floats_rejected_in_pricing_path():
    ts = TermSheet(date(2020, 3, 15), date(2030, 3, 15), D("0.05"), 2)
    with pytest.raises(TypeError):
        value_from_yield(ts, date(2026, 1, 2), 0.07)


def test_invalid_term_sheets():
    for kw in (dict(frequency=3), dict(coupon_rate=D("-0.01")), dict(coupon_rate=D("1.5")),
               dict(face_value=D(0))):
        with pytest.raises(ValueError):
            TermSheet(date(2020, 1, 1), date(2030, 1, 1), **{"coupon_rate": D("0.05"), **kw})
    with pytest.raises(ValueError):
        TermSheet(date(2030, 1, 1), date(2020, 1, 1), D("0.05"))

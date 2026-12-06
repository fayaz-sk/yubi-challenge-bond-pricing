"""Yield-based pricing under the SIA/Excel street convention, plus risk and solver.

dirty(y) = sum_k CF_k / (1 + y/f)^(w + k)        (n > 1 remaining coupons)
dirty(y) = (R + C) / (1 + w*y/f)                  (last coupon period, money-market)
clean    = dirty - accrued,  accrued = C_reg * A / E
w = DSC / E  (fraction of the current period remaining)
"""
from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .daycount import DayCount, accrual_days, period_length
from .instrument import TermSheet
from .numeric import D, precise
from .schedule import build_schedule

HUNDRED = Decimal(100)
BUMP = Decimal("0.0001")  # 1bp central-difference bump for risk


@dataclass(frozen=True)
class PricingContext:
    ts: TermSheet
    settle: date
    coupons: tuple          # per-100 coupon cash flows for periods with end > settle
    redemption: Decimal     # per 100
    w: Decimal
    accrued: Decimal
    f: int
    pay_dates: tuple        # adjusted payment dates aligned with coupons


@dataclass(frozen=True)
class Valuation:
    clean: Decimal
    dirty: Decimal
    accrued: Decimal
    ytm: Decimal
    modified_duration: Decimal
    macaulay_duration: Decimal
    convexity: Decimal
    dv01: Decimal
    yield_elasticity: Decimal   # d ln P / d ln y = -ModDur * y


@precise
def make_context(ts: TermSheet, settle: date) -> PricingContext:
    periods = build_schedule(ts)
    if settle < ts.issue_date:
        raise ValueError("settlement precedes issue date")
    if settle >= ts.maturity_date:
        raise ValueError("settlement on/after maturity")
    i = bisect_right([p.end for p in periods], settle)  # first period with end > settle
    p, f, dc = periods[i], ts.frequency, ts.day_count
    E = period_length(dc, f, p.notional_start, p.end)
    A = Decimal(accrual_days(dc, p.start, settle))
    if dc.is_30_360 and not p.is_stub:
        dsc = E - A                                   # Excel/SIA 30/360 rule
    else:
        dsc = Decimal(accrual_days(dc, settle, p.end))
    cpp = HUNDRED * ts.coupon_rate / f
    return PricingContext(
        ts=ts, settle=settle,
        coupons=tuple(cpp * q.coupon_fraction for q in periods[i:]),
        redemption=ts.redemption,
        w=dsc / E, accrued=cpp * A / E, f=f,
        pay_dates=tuple(q.pay_date for q in periods[i:]),
    )


def _dirty(ctx: PricingContext, y: Decimal) -> Decimal:
    f, n = ctx.f, len(ctx.coupons)
    if n == 1:
        return (ctx.redemption + ctx.coupons[0]) / (1 + ctx.w * y / f)
    v = 1 / (1 + y / f)
    disc = v ** ctx.w
    total = Decimal(0)
    last = n - 1
    for k, c in enumerate(ctx.coupons):
        total += (c + ctx.redemption if k == last else c) * disc
        disc *= v
    return total


@precise
def dirty_from_yield(ctx: PricingContext, y) -> Decimal:
    y = D(y)
    if 1 + y / ctx.f <= 0:
        raise ValueError("yield below -frequency: discount factor undefined")
    return _dirty(ctx, y)


@precise
def yield_from_clean(ctx: PricingContext, clean) -> Decimal:
    """Illinois (regula falsi) on a monotone price curve; bracket found by expansion."""
    target = D(clean) + ctx.accrued
    if target <= 0:
        raise ValueError("price must be positive")
    g = lambda y: _dirty(ctx, y) - target  # noqa: E731  (strictly decreasing in y)
    floor = -ctx.f + Decimal("1e-9")
    remaining = max(Decimal(len(ctx.coupons)) / ctx.f, Decimal("0.01"))
    y0 = ctx.ts.coupon_rate + (HUNDRED - target) / (HUNDRED * remaining)
    step = Decimal("0.02")
    a, b = max(y0 - step, floor), y0 + step
    for _ in range(60):
        if g(a) > 0 or a <= floor:
            break
        a = max(a - step, floor); step *= 2
    step = Decimal("0.02")
    for _ in range(60):
        if g(b) < 0:
            break
        b += step; step *= 2
    fa, fb = g(a), g(b)
    if fa < 0 or fb > 0:
        raise ValueError("price outside attainable range for this bond")
    side = 0
    tol_y = Decimal("1e-22")
    for _ in range(200):
        c = (a * fb - b * fa) / (fb - fa)
        fc = g(c)
        if abs(fc) < Decimal("1e-24") or abs(b - a) < tol_y:
            return c
        if fc > 0:
            a, fa = c, fc
            if side == 1:
                fb /= 2
            side = 1
        else:
            b, fb = c, fc
            if side == -1:
                fa /= 2
            side = -1
    raise ArithmeticError("yield solver failed to converge")


@precise
def risk_metrics(ctx: PricingContext, y: Decimal) -> tuple:
    """Central differences on the exact pricing function (consistent with every branch)."""
    p0, up, dn = _dirty(ctx, y), _dirty(ctx, y + BUMP), _dirty(ctx, y - BUMP)
    mod = (dn - up) / (2 * BUMP * p0)
    conv = (up + dn - 2 * p0) / (BUMP * BUMP * p0)
    dv01 = (dn - up) / 2 * Decimal("0.0001") / BUMP
    mac = mod * (1 + y / ctx.f)
    return mod, mac, conv, dv01, -mod * y


@precise
def value_from_yield(ts: TermSheet, settle: date, y) -> Valuation:
    ctx, y = make_context(ts, settle), D(y)
    dirty = dirty_from_yield(ctx, y)
    mod, mac, conv, dv01, el = risk_metrics(ctx, y)
    return Valuation(dirty - ctx.accrued, dirty, ctx.accrued, y, mod, mac, conv, dv01, el)


@precise
def value_from_clean(ts: TermSheet, settle: date, clean) -> Valuation:
    ctx = make_context(ts, settle)
    y = yield_from_clean(ctx, clean)
    return value_from_yield(ts, settle, y)

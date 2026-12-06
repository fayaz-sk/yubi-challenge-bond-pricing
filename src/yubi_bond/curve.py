"""Market data: zero curve (continuous compounding, linear in zero rate) and z-spread pricing."""
from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .instrument import TermSheet
from .numeric import D, precise
from .pricing import make_context, value_from_yield, yield_from_clean, Valuation


@dataclass(frozen=True)
class YieldCurve:
    tenors: tuple   # years, strictly increasing
    zeros: tuple    # continuously compounded zero rates

    @classmethod
    def from_points(cls, pts) -> "YieldCurve":
        pts = sorted((D(t), D(z)) for t, z in pts)
        if not pts:
            raise ValueError("empty curve")
        ts = [t for t, _ in pts]
        if any(t <= 0 for t in ts) or len(set(ts)) != len(ts):
            raise ValueError("curve tenors must be positive and unique")
        return cls(tuple(ts), tuple(z for _, z in pts))

    @precise
    def zero(self, t: Decimal) -> Decimal:
        if t <= self.tenors[0]:
            return self.zeros[0]
        if t >= self.tenors[-1]:
            return self.zeros[-1]
        i = bisect_right(self.tenors, t)
        t0, t1, z0, z1 = self.tenors[i - 1], self.tenors[i], self.zeros[i - 1], self.zeros[i]
        return z0 + (z1 - z0) * (t - t0) / (t1 - t0)

    @precise
    def discount_factor(self, t: Decimal, spread=Decimal(0)) -> Decimal:
        return (-(self.zero(t) + D(spread)) * t).exp()


@precise
def value_from_curve(ts: TermSheet, settle: date, curve: YieldCurve, z_spread=0) -> Valuation:
    ctx = make_context(ts, settle)
    total, n = Decimal(0), len(ctx.coupons)
    for k, (c, pay) in enumerate(zip(ctx.coupons, ctx.pay_dates)):
        if pay <= settle:
            continue
        cf = c + ctx.redemption if k == n - 1 else c
        total += cf * curve.discount_factor(Decimal((pay - settle).days) / 365, z_spread)
    if total == 0:
        raise ValueError("no remaining cash flows after settlement")
    y = yield_from_clean(ctx, total - ctx.accrued)
    return value_from_yield(ts, settle, y)

"""Price elasticity of demand: estimation and quote optimisation (float statistics)."""
from __future__ import annotations

import math
from dataclasses import dataclass

# two-sided 97.5% Student-t quantiles for df = 1..30 (statistical constants, not market data)
_T975 = (12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201,
         2.179, 2.160, 2.145, 2.131, 2.120, 2.110, 2.101, 2.093, 2.086, 2.080, 2.074,
         2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042)


@dataclass(frozen=True)
class ElasticityFit:
    elasticity: float          # d ln Q / d ln P (negative for normal demand)
    log_scale: float
    r2: float
    stderr: float
    ci95: tuple
    n: int


def arc_elasticity(p1: float, q1: float, p2: float, q2: float) -> float:
    """Midpoint (arc) elasticity between two observed (price, quantity) points."""
    if min(p1, q1, p2, q2) <= 0 or p1 == p2:
        raise ValueError("need positive, distinct prices and positive quantities")
    return ((q2 - q1) / ((q1 + q2) / 2)) / ((p2 - p1) / ((p1 + p2) / 2))


def fit_constant_elasticity(prices, quantities) -> ElasticityFit:
    """OLS on ln Q = a + e ln P; returns e with standard error and 95% t-interval."""
    n = len(prices)
    if n != len(quantities) or n < 3:
        raise ValueError("need >= 3 paired observations")
    if min(prices) <= 0 or min(quantities) <= 0:
        raise ValueError("prices and quantities must be positive")
    x = [math.log(p) for p in prices]
    y = [math.log(q) for q in quantities]
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x)
    if sxx == 0:
        raise ValueError("no price variation")
    e = sum((a - mx) * (b - my) for a, b in zip(x, y)) / sxx
    a0 = my - e * mx
    sse = sum((b - (a0 + e * a)) ** 2 for a, b in zip(x, y))
    sst = sum((b - my) ** 2 for b in y)
    df = n - 2
    se = math.sqrt(sse / df / sxx)
    t = _T975[df - 1] if df <= 30 else 1.96
    return ElasticityFit(e, a0, 1.0 if sst == 0 else 1 - sse / sst, se, (e - t * se, e + t * se), n)


def optimal_price(marginal_cost: float, elasticity: float) -> float:
    """Lerner/Amoroso-Robinson optimum P* = MC * |e| / (|e| - 1); requires elastic demand."""
    e = abs(elasticity)
    if marginal_cost <= 0:
        raise ValueError("marginal cost must be positive")
    if e <= 1:
        raise ValueError("inelastic demand (|e| <= 1): no finite profit-maximising price")
    return marginal_cost * e / (e - 1)


def revenue_signal(elasticity: float) -> str:
    e = abs(elasticity)
    return "raise_price" if e < 1 else ("cut_price" if e > 1 else "revenue_flat")

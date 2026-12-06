"""Exact-decimal helpers. No binary floats ever enter the pricing path."""
from __future__ import annotations

import functools
from decimal import ROUND_HALF_EVEN, Decimal, localcontext

PRECISION = 40  # significant digits; far beyond any quoting convention


def D(x) -> Decimal:
    """Convert str/int/Decimal to Decimal. Floats are rejected on purpose."""
    if isinstance(x, Decimal):
        return x
    if isinstance(x, bool) or isinstance(x, float):
        raise TypeError(f"binary float/bool not allowed in pricing path: {x!r}")
    return Decimal(x)


def precise(fn):
    """Run fn under a fixed, thread-local decimal context (prec=40, half-even)."""

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        with localcontext() as ctx:
            ctx.prec = PRECISION
            ctx.rounding = ROUND_HALF_EVEN
            return fn(*args, **kwargs)

    return wrapper


def fmt(x: Decimal, places: int) -> str:
    """Canonical fixed-point string (half-even). Byte-stable output."""
    with localcontext() as ctx:
        ctx.prec = PRECISION
        return format(x.quantize(Decimal(1).scaleb(-places)), "f")

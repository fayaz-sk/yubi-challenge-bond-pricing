"""Deterministic batch pricing: error-isolated, order-stable, worker-count independent."""
from __future__ import annotations

import hashlib
import json
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from decimal import Decimal, InvalidOperation

from .curve import YieldCurve, value_from_curve
from .instrument import TermSheet
from .numeric import D, fmt
from .pricing import Valuation, value_from_clean, value_from_yield

_CURVES: dict = {}
_EXPECTED = (ValueError, KeyError, TypeError, ArithmeticError, InvalidOperation)


def _init(curves):
    global _CURVES
    _CURVES = curves


def load_curves(raw: dict) -> dict:
    return {name: YieldCurve.from_points(pts) for name, pts in raw.items()}


def _render(v: Valuation) -> dict:
    return {
        "clean_price": fmt(v.clean, 8), "dirty_price": fmt(v.dirty, 8),
        "accrued": fmt(v.accrued, 8), "ytm": fmt(v.ytm, 10),
        "modified_duration": fmt(v.modified_duration, 8),
        "macaulay_duration": fmt(v.macaulay_duration, 8),
        "convexity": fmt(v.convexity, 6), "dv01": fmt(v.dv01, 8),
        "yield_elasticity": fmt(v.yield_elasticity, 8),
    }


def price_request(req: dict) -> dict:
    rid = req.get("id")
    try:
        ts = TermSheet.from_dict(req["term_sheet"])
        settle = date.fromisoformat(req["settlement"])
        if "yield" in req:
            v = value_from_yield(ts, settle, D(req["yield"]))
        elif "clean_price" in req:
            v = value_from_clean(ts, settle, D(req["clean_price"]))
        elif "curve" in req:
            v = value_from_curve(ts, settle, _CURVES[req["curve"]], D(req.get("z_spread", 0)))
        else:
            raise ValueError("request needs one of: yield, clean_price, curve")
        return {"id": rid, "status": "ok", **_render(v)}
    except _EXPECTED as e:
        return {"id": rid, "status": "error", "error": f"{type(e).__name__}: {e}"}


def price_batch(requests: list, curves: dict | None = None, workers: int = 1,
                chunksize: int = 256) -> list:
    curves = curves or {}
    if workers <= 1:
        _init(curves)
        return [price_request(r) for r in requests]
    with ProcessPoolExecutor(max_workers=workers, initializer=_init, initargs=(curves,)) as ex:
        return list(ex.map(price_request, requests, chunksize=chunksize))  # order preserved


def canonical_json(results: list) -> str:
    return "\n".join(json.dumps(r, sort_keys=True, separators=(",", ":")) for r in results) + "\n"


def digest(results: list) -> str:
    return hashlib.sha256(canonical_json(results).encode()).hexdigest()


def load_requests(path: str):
    with open(path) as fh:
        doc = json.load(fh, parse_float=Decimal)
    return doc["requests"], load_curves(doc.get("curves", {}))

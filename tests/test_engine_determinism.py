import json
from decimal import Decimal

from yubi_bond.bench import make_requests, make_term_sheets
from yubi_bond.engine import canonical_json, digest, load_curves, price_batch, price_request
from yubi_bond.schedule import build_schedule


def test_batch_order_and_worker_independence():
    reqs = make_requests(make_term_sheets(60, 3), 5, 3, "yield")
    a = price_batch(reqs, workers=1)
    b = price_batch(reqs, workers=3, chunksize=7)
    assert [r["id"] for r in a] == [r["id"] for r in reqs]
    assert canonical_json(a) == canonical_json(b) and digest(a) == digest(b)


def test_cache_state_does_not_change_output():
    reqs = make_requests(make_term_sheets(40, 5), 3, 5, "clean_price")
    build_schedule.cache_clear()
    cold = digest(price_batch(reqs))
    warm = digest(price_batch(reqs))
    assert cold == warm


def test_error_isolation_does_not_poison_batch():
    reqs = make_requests(make_term_sheets(5, 1), 1, 1, "yield")
    bad = {"id": "bad", "term_sheet": {"issue_date": "nope"}, "settlement": "2026-01-01", "yield": "0.05"}
    out = price_batch(reqs[:2] + [bad, {"id": "empty"}] + reqs[2:])
    assert [r["status"] for r in out].count("error") == 2
    assert all(r["status"] == "ok" for r in out if r["id"] not in ("bad", "empty"))


def test_curve_pricing_and_spread_monotonicity():
    curves = load_curves({"C": [[1, Decimal("0.05")], [10, Decimal("0.07")]]})
    ts = {"issue_date": "2024-01-10", "maturity_date": "2031-01-10", "coupon_rate": "0.08"}
    from yubi_bond import engine
    engine._init(curves)
    px = [Decimal(price_request({"id": i, "term_sheet": ts, "settlement": "2026-12-04",
                                 "curve": "C", "z_spread": s})["clean_price"])
          for i, s in enumerate(["0", "0.005", "0.01"])]
    assert px[0] > px[1] > px[2]


def test_curve_zero_coupon_matches_closed_form():
    from datetime import date
    from yubi_bond.calendars import BusinessDayConvention
    from yubi_bond.curve import YieldCurve, value_from_curve
    from yubi_bond.instrument import TermSheet
    c = YieldCurve.from_points([(1, Decimal("0.05")), (10, Decimal("0.05"))])
    ts = TermSheet(date(2026, 1, 5), date(2029, 1, 5), Decimal(0), 1, bdc=BusinessDayConvention.NONE)
    v = value_from_curve(ts, date(2026, 1, 5), c)
    t = Decimal((date(2029, 1, 5) - date(2026, 1, 5)).days) / 365
    assert abs(v.clean - 100 * (-Decimal("0.05") * t).exp()) < Decimal("1e-12")


def test_output_is_canonical_json():
    reqs = make_requests(make_term_sheets(2, 9), 1, 9, "yield")
    for line in canonical_json(price_batch(reqs)).splitlines():
        assert json.dumps(json.loads(line), sort_keys=True, separators=(",", ":")) == line


def test_missing_mode_reports_error():
    r = price_request({"id": "x", "settlement": "2026-01-01",
                       "term_sheet": {"issue_date": "2020-01-01", "maturity_date": "2030-01-01", "coupon_rate": "0.05"}})
    assert r["status"] == "error"

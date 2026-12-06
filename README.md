# yubi-challenge — Problem 1: High-Precision Bond Pricing Engine

Deterministic, exact-decimal (40-digit) bond pricing: term-sheet conventions, day-count fractions,
cash-flow schedules, market-data (zero curve + z-spread), yield/price solving, risk, and price elasticity of demand.
**Runtime dependencies: none (Python 3.12 stdlib).** `pytest` is the only (pinned) test dependency.

## One command (builds + runs end to end, ~40 s)

```bash
make run            # docker build + docker run  (tests -> sample pricing -> benchmark)
# no Docker:  make run-local
```

`make run` uses a reduced 500-sheet benchmark to stay well under 3 minutes. The full 2,000-sheet workload
reported in SUBMISSION.md: `PYTHONPATH=src python3 -m yubi_bond bench` (Windows PowerShell: `$env:PYTHONPATH="src"; python -m yubi_bond bench`).
Without `make` or Docker on Windows: `pip install -r requirements.txt`, set `PYTHONPATH=src`, then `python -m pytest`.

## Execution flow

```
JSON request ─► TermSheet.from_dict (validate, immutable, hashable)
             ─► build_schedule (LRU-cached): backward from maturity, EOM rule, short-first stub,
                business-day-adjusted pay dates
             ─► make_context: period containing settlement, A/E/DSC → w, accrued, remaining coupons
             ─► yield ► price   |  clean price ► yield (Illinois solver)  |  curve + z-spread ► price ► implied yield
             ─► risk: modified/Macaulay duration, convexity, DV01, d ln P / d ln y
             ─► canonical JSON (sorted keys, fixed decimals) + SHA-256 digest
```

## Layout

| Path | Purpose |
|---|---|
| `src/yubi_bond/daycount.py` | 30/360 US, 30E/360, ACT/360, ACT/365F, ACT/ACT ISDA & ICMA |
| `src/yubi_bond/calendars.py`, `schedule.py` | business-day conventions, holidays, EOM, stubs |
| `src/yubi_bond/pricing.py` | street-convention pricing, accrued, solver, risk |
| `src/yubi_bond/curve.py` | zero curve, z-spread valuation |
| `src/yubi_bond/elasticity.py` | demand-elasticity fit (log-log OLS, 95% CI), arc elasticity, optimal quote |
| `src/yubi_bond/engine.py` | deterministic, error-isolated batch pricing (optional process pool) |
| `tests/` | 42 tests: parity with Excel PRICE/YIELD docs, par/round-trip/monotonicity properties, determinism |
| `SUBMISSION.md` | write-up (≤ 800 words) |

## Commands

```bash
PYTHONPATH=src python3 -m yubi_bond price data/sample_requests.json --table [--workers N] [--out f.json]
PYTHONPATH=src python3 -m yubi_bond bench [--sheets 2000 --per-sheet 10]
make test
```

Request modes: `"yield"`, `"clean_price"`, or `"curve"` (+ optional `"z_spread"`). Bad requests return
`status: "error"` for that item only; the batch continues.

## Scope limits (explicit)

Fixed-rate bullet bonds with a short first stub. Not modelled: long first / odd last coupons, ex-coupon periods,
amortisation, floaters, optionality.

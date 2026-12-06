# Problem 1 – High-Precision Bond Pricing Engine
**Candidate Name:** Shaik Fayaz
**Institution & Roll Identifier:** VIT-AP University | 23BCE9993
**GitHub Repository Link:** https://github.com/fayaz-sk/yubi-challenge-bond-pricing
**Target Commit Hash:** ae6e157481b296b4f1968b5a71d3747b6808f5b5

## 1. Problem Definition
Price fixed-rate bonds deterministically and fast from market inputs (yield, clean price, or a zero curve) under real term-sheet conventions: day counts, coupon schedules, business-day rules, stubs. Outputs must be bit-reproducible, and must include risk and a price-elasticity view.

## 2. Solution Approach with Use Case
1. A desk submits a JSON batch: term sheet, settlement date, and one of yield / clean price / curve + z-spread.
2. Engine builds (and caches) the schedule, computes accrued, then prices or solves the yield.
3. Each bond returns clean, dirty, accrued, YTM, modified/Macaulay duration, convexity, DV01, d ln P/d ln y.
4. Demand module fits constant elasticity ε from (price, volume) history and returns an optimal quote P* = MC·|ε|/(|ε|−1).

Trade-offs: `Decimal` (exactness, reproducibility) over floats (speed). Yield pricing uses unadjusted coupon dates (market convention); curve discounting uses business-day-adjusted payment dates (cash timing).

## 3. User Interface
CLI with JSON in/out plus a human table (`--table`). No GUI; the batch/audit use case needs byte-stable output.

## 4. System Architecture & Technical Approach
Street convention: dirty = Σ CF_k/(1+y/f)^(w+k), w = DSC/E, accrued = C·A/E; last period uses simple interest (SIA/Excel). Parity-checked against the Excel PRICE/YIELD documentation examples (94.63436162; 6.5%).
- Fixed 40-digit context, half-even; floats are rejected at the API boundary.
- One `pow` per bond, then iterated multiplication, so cost is O(n) multiplies.
- Illinois regula-falsi solver with expanding bracket (monotone price ⇒ guaranteed bracket, no derivative branches).
- Risk by central differences on the exact pricer, consistent across every branch.
- Schedule LRU cache keyed by the immutable term sheet; process pool preserves order.
- Elasticity: log-log OLS with t-based 95% CI.

## 5. Invariants, Concurrency & Edge Conditions
Invariants (all tested): price = par on a coupon date when y = coupon (to 1e-25); yield↔price round trip <1e-15; price strictly decreasing in yield; dirty = clean + accrued; accrued = 0 on coupon dates; zero-coupon Macaulay duration = maturity; **output byte-identical across 1 vs N workers and cold vs warm cache**; one bad request never affects others.
Edges: leap-day and Feb-EOM schedules, 30/360 Feb rules, modified-following month-end, holiday chains, short-first stub, last-period pricing, settlement at/after maturity, unattainable prices (rejected, not guessed), yields ≤ −f, distressed/premium prices (20–250), invalid term sheets.

## 6. Empirical Benchmarks
Seed 7, 2,000 random term sheets (all conventions), 20,000 requests/mode; nothing hardcoded. Two environments:
| Metric | Linux, Py 3.12.3, 1 vCPU | Windows 11, Py 3.15.2, 8 CPUs |
|---|---|---|
| Yield→price, warm | 3,791/s | 1,800/s |
| Yield→price, cold cache | 2,259/s | 1,031/s |
| Price→yield solver | 966/s | 365/s |
| Latency p50/p95/p99 | 253/514/822 µs | 1.33/2.73/4.11 ms |
| Multi-worker vs 1 | 0.92× (2 workers) | 1.40× (8 workers) |
Output SHA-256 was identical across both platforms, Python versions, and worker counts. Of 20,000 solver requests, 51 were rejected as unattainable prices (e.g. 123 for a bond 9 days from maturity), which is correct. `make run` uses a 500-sheet workload (~1 min total).

## 7. Trade-Off Analysis & Scalability Limits
Exactness trades throughput for reproducibility (not benchmarked against a float baseline). At 10× volume the bottlenecks are pure-Python Decimal CPU time, the solver (≈4× slower than pricing), and the 8,192-entry schedule cache.
Remediation: shard by term-sheet hash across cores (determinism already verified); add a scaled-int64 fixed-point kernel (Rust/NumPy) for bulk repricing, with Decimal as the oracle that must match; warm-start the solver from the previous yield with Newton steps.
Not modelled: long/odd coupons, ex-coupon, optionality, floaters.

## 8. AI Assistance Audit Log
Tool: Claude (Anthropic) generated the code and tests; I reviewed and ran them.
1. **Float leak:** the first `period_length` used `365 / freq`, a binary float in an exact-decimal path, plus a dead helper. Found in review; replaced with `Decimal(365)/freq`, and a test now rejects floats.
2. **Wrong test assumption:** tests asserted exact `dirty == clean + accrued`. They failed because the engine computes at 40 digits while test arithmetic ran in Python's default 28-digit context. Diagnosis: precision-context mismatch, not an engine bug. Fix: tolerance-based asserts; the engine keeps its own context.

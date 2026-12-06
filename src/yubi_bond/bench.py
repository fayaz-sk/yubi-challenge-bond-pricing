"""Seeded synthetic workload + benchmark harness (no hardcoded results)."""
from __future__ import annotations

import json
import os
import platform
import random
import statistics
import sys
import time
from datetime import date, timedelta

from .engine import digest, price_batch, price_request
from .schedule import build_schedule

DCS = ["30/360", "30E/360", "ACT/360", "ACT/365F", "ACT/ACT ISDA", "ACT/ACT ICMA"]


def make_term_sheets(n: int, seed: int) -> list:
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        issue = date(2015, 1, 1) + timedelta(days=rng.randrange(0, 3650))
        out.append({
            "issue_date": issue.isoformat(),
            "maturity_date": (issue + timedelta(days=rng.randrange(400, 365 * 30))).isoformat(),
            "coupon_rate": f"{rng.uniform(0, 0.12):.4f}",
            "frequency": rng.choice([1, 2, 2, 4, 12]),
            "day_count": rng.choice(DCS),
            "bdc": rng.choice(["MODIFIED_FOLLOWING", "FOLLOWING", "PRECEDING", "NONE"]),
        })
    return out


def make_requests(sheets: list, per_sheet: int, seed: int, mode: str) -> list:
    rng = random.Random(seed + 1)
    reqs = []
    for i, ts in enumerate(sheets):
        issue = date.fromisoformat(ts["issue_date"])
        mat = date.fromisoformat(ts["maturity_date"])
        for j in range(per_sheet):
            span = (mat - issue).days
            settle = issue + timedelta(days=rng.randrange(0, max(span - 1, 1)))
            r = {"id": f"B{i}-{j}", "term_sheet": ts, "settlement": settle.isoformat()}
            if mode == "yield":
                r["yield"] = f"{rng.uniform(0.005, 0.15):.6f}"
            else:
                r["clean_price"] = f"{rng.uniform(60, 130):.4f}"
            reqs.append(r)
    return reqs


def _timed(reqs, workers):
    t0 = time.perf_counter()
    res = price_batch(reqs, workers=workers)
    return res, time.perf_counter() - t0


def run_bench(n_sheets=2000, per_sheet=10, seed=7, workers=None, out_path=None) -> dict:
    workers = workers or max(2, os.cpu_count() or 1)
    sheets = make_term_sheets(n_sheets, seed)
    y_reqs = make_requests(sheets, per_sheet, seed, "yield")
    p_reqs = make_requests(sheets, per_sheet, seed, "clean_price")
    report = {"env": {"python": sys.version.split()[0], "platform": platform.platform(),
                      "cpus": os.cpu_count(), "workers_tested": workers, "seed": seed},
              "workload": {"term_sheets": n_sheets, "requests_per_mode": len(y_reqs)}}

    build_schedule.cache_clear()
    cold, t_cold = _timed(make_requests(sheets, 1, seed, "yield"), 1)
    report["cold_cache_yield_to_price"] = {"requests": len(cold), "seconds": round(t_cold, 3),
                                           "per_sec": round(len(cold) / t_cold)}
    seq, t_seq = _timed(y_reqs, 1)
    report["warm_yield_to_price_1w"] = {"requests": len(seq), "seconds": round(t_seq, 3),
                                        "per_sec": round(len(seq) / t_seq)}
    sol, t_sol = _timed(p_reqs, 1)
    report["price_to_yield_solver_1w"] = {"requests": len(sol), "seconds": round(t_sol, 3),
                                          "per_sec": round(len(sol) / t_sol),
                                          "errors": sum(r["status"] != "ok" for r in sol)}
    par, t_par = _timed(y_reqs, workers)
    report[f"warm_yield_to_price_{workers}w"] = {"seconds": round(t_par, 3),
                                                 "per_sec": round(len(par) / t_par),
                                                 "speedup_vs_1w": round(t_seq / t_par, 2)}
    report["determinism"] = {"sha256_1w": digest(seq), "sha256_nw": digest(par),
                             "identical": digest(seq) == digest(par),
                             "errors_in_yield_run": sum(r["status"] != "ok" for r in seq)}
    lat = []
    for r in y_reqs[:5000]:
        t0 = time.perf_counter_ns()
        price_request(r)
        lat.append((time.perf_counter_ns() - t0) / 1000)
    lat.sort()
    q = lambda p: round(lat[min(len(lat) - 1, int(p * len(lat)))], 1)  # noqa: E731
    report["latency_us_per_bond"] = {"p50": q(0.50), "p95": q(0.95), "p99": q(0.99),
                                     "mean": round(statistics.fmean(lat), 1)}
    if out_path:
        with open(out_path, "w") as fh:
            json.dump(report, fh, indent=2, sort_keys=True)
    return report

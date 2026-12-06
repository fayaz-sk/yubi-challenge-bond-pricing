"""CLI: `python -m yubi_bond {price|bench}`"""
from __future__ import annotations

import argparse
import json
import sys

from .bench import run_bench
from .engine import canonical_json, digest, load_requests, price_batch


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="yubi_bond")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("price", help="price a JSON file of requests")
    p.add_argument("input")
    p.add_argument("--out")
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--table", action="store_true", help="human-readable table on stderr")
    b = sub.add_parser("bench", help="seeded synthetic benchmark")
    b.add_argument("--sheets", type=int, default=2000)
    b.add_argument("--per-sheet", type=int, default=10)
    b.add_argument("--workers", type=int)
    b.add_argument("--out", default="benchmarks/latest.json")
    a = ap.parse_args(argv)

    if a.cmd == "price":
        reqs, curves = load_requests(a.input)
        res = price_batch(reqs, curves, workers=a.workers)
        text = canonical_json(res)
        if a.out:
            open(a.out, "w").write(text)
        else:
            sys.stdout.write(text)
        if a.table:
            print(f"{'id':<27}{'status':<7}{'clean':>14}{'accrued':>12}{'ytm':>14}{'modDur':>10}{'dv01':>10}",
                  file=sys.stderr)
            for r in res:
                if r["status"] == "ok":
                    print(f"{r['id']:<27}{'ok':<7}{r['clean_price'][:12]:>14}{r['accrued'][:10]:>12}"
                          f"{r['ytm'][:12]:>14}{r['modified_duration'][:8]:>10}{r['dv01'][:8]:>10}",
                          file=sys.stderr)
                else:
                    print(f"{r['id']:<27}ERROR  {r['error']}", file=sys.stderr)
        print(f"sha256={digest(res)} n={len(res)}", file=sys.stderr)
        return 0
    rep = run_bench(a.sheets, a.per_sheet, workers=a.workers, out_path=a.out)
    print(json.dumps(rep, indent=2, sort_keys=True))
    return 0 if rep["determinism"]["identical"] else 1

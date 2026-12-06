#!/bin/sh
# End-to-end: tests -> sample pricing (twice, 1 vs 2 workers, digests must match) -> benchmark.
set -eu
export PYTHONPATH="${PYTHONPATH:-src}"
echo "== [1/3] invariant + unit tests =="
python3 -m pytest
echo "== [2/3] sample evaluation data =="
python3 -m yubi_bond price data/sample_requests.json --table --out /tmp/out_1w.json 2>/tmp/e1; cat /tmp/e1
python3 -m yubi_bond price data/sample_requests.json --workers 2 --out /tmp/out_2w.json 2>/dev/null
cmp /tmp/out_1w.json /tmp/out_2w.json && echo "determinism: 1-worker and 2-worker outputs byte-identical"
echo "== [3/3] benchmark (seeded, reduced 500-sheet workload) =="
python3 -m yubi_bond bench --sheets 500 --out benchmarks/latest.json

IMAGE ?= yubi-bond-engine:1.0.0

.PHONY: run run-local test bench price
# One command: build the container and run tests + sample pricing + benchmark end to end (< 3 min)
run:
	docker build -t $(IMAGE) . && docker run --rm $(IMAGE)

run-local:
	sh scripts/run_all.sh

test:
	PYTHONPATH=src python3 -m pytest

price:
	PYTHONPATH=src python3 -m yubi_bond price data/sample_requests.json --table

bench:
	PYTHONPATH=src python3 -m yubi_bond bench

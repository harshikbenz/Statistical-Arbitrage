PYTHON ?= python3.12
P = .venv/bin/python
CLI = $(P) -m statarb.cli
.PHONY: setup tiny test demo reproduce
setup:
	$(PYTHON) -m venv .venv
	$(P) -m pip install -r requirements.lock
	$(P) -m pip install --no-build-isolation -e '.[parquet]'
tiny:
	$(CLI) tiny
test:
	$(P) -m pytest -q
demo:
	@test -f data/synthetic/manifest.json || $(CLI) generate
	$(CLI) run --out runs/demo-$$(date +%Y%m%d-%H%M%S)
reproduce:
	$(CLI) validate --dataset data/etf-study
	$(CLI) run --config configs/public.yaml --out runs/etf-$$(date +%Y%m%d-%H%M%S)

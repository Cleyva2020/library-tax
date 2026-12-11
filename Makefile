# Experiments write raw results to results/; `reproduce` regenerates every figure and number
# from those files without searching. `run` repeats the experiments (about 40 min).
PY ?= .venv/bin/python
export PYTHONPATH := src
ARC_COMMIT := 399030444e0ab0cc8b4e199870fb20b863846f34

.PHONY: test lint reproduce recount run data

test: lint
	$(PY) -m pytest

lint:
	$(PY) -m ruff check src tests scripts
	$(PY) -m ruff format --check src tests scripts

reproduce:
	$(PY) -m library_tax.analysis

recount:
	$(PY) scripts/recount.py

run: data/arc-agi-1/data
	test "$$(git -C data/arc-agi-1 rev-parse HEAD)" = "$(ARC_COMMIT)"
	$(PY) -m library_tax.experiment main
	$(PY) -m library_tax.experiment transfer
	$(PY) -m library_tax.experiment tiebreaks
	$(PY) -m library_tax.task_weights
	$(PY) -m library_tax.after_results
	$(PY) -m library_tax.swapped
	$(PY) -m library_tax.router
	$(PY) -m library_tax.analysis

data: data/arc-agi-1/data

data/arc-agi-1/data:
	git clone https://github.com/fchollet/ARC-AGI data/arc-agi-1
	git -C data/arc-agi-1 checkout $(ARC_COMMIT)

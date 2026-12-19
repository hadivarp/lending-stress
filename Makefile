# One command rebuilds every published number from the public APIs.
#   make reproduce
#
# No API keys, no accounts, no third-party Python packages.
#
# The steps run in the order the study was built, and that order is the method:
# the challenger is frozen to disk before the holdout is ever read.

PY := cd src && PYTHONPATH=. python3

.PHONY: reproduce ingest labels baselines freeze holdout results clean

reproduce: ingest freeze holdout results
	@echo
	@echo "All published figures rebuilt in data/results.json"

## 1. download the panel and apply the frozen label definition
ingest:
	$(PY) ingest.py

labels:
	$(PY) report_labels.py

## 2. baselines, taxonomy and the leak check -- training data only
baselines:
	$(PY) run_baselines.py

## 3. fit the challenger, compare at matched budgets, write frozen_model.json
freeze:
	$(PY) fit_challenger.py
	$(PY) freeze.py

## 4. open the holdout once, against the frozen coefficients
holdout:
	$(PY) evaluate_holdout.py
	$(PY) robustness_checks.py

results:
	$(PY) export_results.py

clean:
	rm -f data/lending.db data/results.json
	rm -rf raw/*.json.gz

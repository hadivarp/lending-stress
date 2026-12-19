# One command rebuilds every published number from the public APIs.
#   make reproduce
#
# No API keys, no accounts, no third-party Python packages.

PY := cd src && PYTHONPATH=. python3

.PHONY: reproduce ingest labels baselines freeze holdout results clean

reproduce: ingest freeze holdout results
	@echo
	@echo "All published figures rebuilt in data/results.json"

ingest:
	$(PY) ingest.py

labels:
	$(PY) report_labels.py

baselines:
	$(PY) run_day2.py

freeze:
	$(PY) run_day3.py
	$(PY) freeze.py

holdout:
	$(PY) run_day4.py
	$(PY) run_day4_extras.py

results:
	$(PY) export_results.py

clean:
	rm -f data/lending.db data/results.json
	rm -rf raw/*.json.gz

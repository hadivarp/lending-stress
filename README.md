# Lending-pool stress: how early can you see it coming?

When a lending pool's **utilization** — the share of deposited money currently
lent out — reaches 100%, depositors cannot withdraw. This project asks a narrow,
checkable question: looking only at public data available on the day, how often
can that be seen coming 1, 3 or 7 days ahead?

The answer is measured against simple baselines, on a holdout period that is not
examined until the method is frozen. If the baselines win, that is the result.

## Data

All sources are free, keyless, and logged with the exact URL and timestamp of
every request (`fetch_log` table), so any number can be traced to its source.

| Source | Use |
| --- | --- |
| [`yields.llama.fi/poolsBorrow`](https://yields.llama.fi/poolsBorrow) | pool universe |
| [`yields.llama.fi/chartLendBorrow/{pool}`](https://yields.llama.fi/chartLendBorrow/e880e828-ca59-4ec6-8d4f-27182a4dc23d) | daily supply/borrow history |
| [`api.v3.aave.com/graphql`](https://aave.com/docs/llms.txt) | hourly live rates |
| [governance.aave.com](https://governance.aave.com/t/rseth-incident-report-april-20-2026/24580) | primary incident records |

## Result

A one-line rule — flag any pool above 90% utilization — caught **80.0%**
(95% CI 54.8-93.0) of stress events in 2022-2025 and **54.2%** (35.1-72.1) in
the sealed 2026 holdout.

A four-feature logistic regression, frozen before the holdout was opened, did
not beat it: **45.8%** against the baseline's **41.7%** at a matched budget of
1,000 flagged pool-days, with overlapping confidence intervals. Under the
pre-registered rule in [docs/PREREGISTRATION.md](docs/PREREGISTRATION.md) that
is a tie, and nothing was adjusted afterwards.

The split that explains the drop: slow squeezes are catchable (11 of 14 in
2026), sudden ones are not (2 of 10).

Read [docs/LIMITATIONS.md](docs/LIMITATIONS.md) before quoting any of this —
particularly that catching one event costs roughly 250 flagged pool-days, which
makes this a watchlist rather than an alarm.

## Reproducing

```sh
make reproduce
```

Python 3.9+, no third-party packages, no API keys, no accounts.

The steps run in the order the study was built, and that order *is* the method —
the challenger is written to disk before the holdout is ever read:

| Step | Script | What it does |
| --- | --- | --- |
| 1 | `ingest.py` · `report_labels.py` | Download 189 pools, apply the frozen label definition |
| 2 | `run_baselines.py` | Taxonomy, point-in-time features, leak check, baselines — training data only |
| 3 | `fit_challenger.py` · `freeze.py` | Fit the challenger, compare at matched budgets, write `data/frozen_model.json` |
| 4 | `evaluate_holdout.py` · `robustness_checks.py` | Open the holdout once, against the frozen coefficients |
| — | `export_results.py` | Write every published figure to `data/results.json` |

`docs/PREREGISTRATION.md` is committed in the commit *before* the one that runs
step 4. That ordering is visible in `git log` and is what makes the sealed-holdout
claim checkable rather than asserted.

Shared modules: `dataset.py` (assembles the panel), `labels.py` (episode
definition), `features.py`, `evaluate.py`, `model.py`, `stats.py` (Wilson
intervals), `split.py` (the train/holdout boundary and its guard).

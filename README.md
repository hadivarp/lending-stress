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

## Status

Day 1 of 5 complete: data ingested, label definition frozen, limitations
recorded. No model has been fitted and the holdout has not been evaluated.

See [docs/LIMITATIONS.md](docs/LIMITATIONS.md) for what these numbers cannot say.

## Reproducing

```sh
cd src
python3 ingest.py        # ~2.5 min, writes data/lending.db and raw/ cache
python3 report_labels.py # label counts under the frozen spec
```

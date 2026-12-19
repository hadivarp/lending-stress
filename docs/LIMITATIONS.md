# Known limitations

Recorded as they are discovered, before any result is produced. Nothing here is
resolved by the modelling; each one bounds what the published numbers can mean.

## 1. Survivorship bias in the pool universe
Pools are discovered from DefiLlama's *current* `poolsBorrow` snapshot. A pool
that shut down entirely before today cannot appear, so the history under-counts
failures. Partially mitigated: discovery uses a $25M threshold while scoring
uses $50M, so pools that have since shrunk still contribute the days when they
were large. Not mitigated: pools that are gone.

## 2. Lookahead on size — removed
A pool-day is only scoreable if the pool was >= $50M **on that day**, not if it
is >= $50M today. Without this, the universe would be chosen using information
from the future.

## 3. Daily granularity
`chartLendBorrow` returns roughly one point per day. Any warning this produces
is a 1-3 day warning, not an intraday one. The April 2026 Aave episode moved
from 88.6% to 100% inside a single daily bar.

## 4. Gaps in the source series
Days are missing from DefiLlama's history, including 19-21 April 2026 for the
Aave v3 Ethereum WETH pool — inside the largest episode in the dataset. Missing
days are left missing; they are never interpolated.

## 5. Utilization above 1.0
54 of 118,033 pool-days (0.046%) report borrow > supply, maximum 1.2241, mostly
on morpho-blue. Cause not yet established. These are kept as observed and
flagged, not clipped, because clipping would hide the anomaly.

## 6. Very small training sample
16 stress onsets in the training period (2022-07 to 2025-12) across only 8
distinct pools, 9 of which come from just two pools (sparklend/DAI and
compound-v3/USDC). This is far too few to fit anything beyond a rule with one
or two parameters. Any model with more capacity will memorise these events.

## 7. Events are not independent
26 of the holdout onsets look like 26 trials but are not: 12 of them fall in
April 2026 and share a single cause. Confidence intervals that assume
independence will therefore be too narrow. Results are reported both per-onset
and per-cluster.

## 8. The label definition is a choice
`stress_utilization = 0.98` and `min_excess_over_own_normal = 0.10` are
judgement calls. Episode counts across a 0.97-0.99 x 0.05-0.15 grid range from
37 to 92, degrading smoothly with no cliff at the chosen setting. A robustness
table reports headline metrics under the flat-98% label as well.

## 9. The dated-incident test was dropped, not used
The plan was to tag an episode as a shock if a dated incident from
`api.llama.fi/hacks` landed nearby. Measured against training days, an incident
of >= $10M falls within 2 days of **17.7% of all days** — it fires on one day in
six regardless of whether anything is wrong. Restricting to the pool's own chain
does not help, because almost every large hack lists Ethereum among its chains,
so a Curve exploit and a centralised-exchange breach look identical to the
filter. Incidents are therefore recorded as an annotation beside each onset and
play no part in classification.

## 10. Precision is very low, and that is the real result
Catching events at these horizons costs roughly 250 flagged pool-days per event
caught. This is a watchlist that narrows attention, not an alarm that can be
acted on directly. Any presentation implying otherwise would be dishonest.

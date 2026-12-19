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

## 11. The contagion feature was hypothesised from the holdout
"How many sibling pools on the same protocol and chain entered stress in the
last two days" is a sensible idea, and it is point-in-time safe to compute. But
the reason anyone thought of it is April 2026, where Aave WETH broke first and
USDC/USDT followed a day later — and April 2026 is in the holdout.

On training data it is worthless: contagion was 0 on every one of the three days
before 15 of the 16 training onsets, and as a standalone rule it caught 0 of 4
shocks. It is therefore excluded from the frozen model.

It will be reported on the holdout as an exploratory note, clearly marked. It
cannot count as validation of anything, because the hypothesis came from the
data it would be tested on. Stating this is the only honest way to use it.

## 12. The challenger rediscovered the baseline
Fitted on training data, the logistic regression put a standardised coefficient
of +2.82 on raw utilization and between -0.45 and +0.36 on everything else. It
is, to three significant figures, B1 with extra steps. It ties B1 at every flag
budget tested and beats it nowhere.

## 13. Lead time is censored at the horizon
Lead times are measured inside the 3-day warning window, so the maximum
observable value is 3. A reported median of "3 days" means "at least 3 days",
not "exactly 3". Measuring true lead would require widening the window, which
would change the target definition and was not pre-registered.

## 14. Two holdout onsets had no usable run-up data
26 onsets occurred in the holdout but only 24 are scoreable: two had no
scoreable observation in the three days before them (data gap, or the pool was
mid-episode). They are excluded from recall rather than counted as misses.

## 15. The headline degradation is not statistically resolvable either
The backtest recall of 80.0% (12 of 15 events) and the holdout recall of 54.2%
(13 of 24) differ by 25.8 points, but a Newcombe interval for that difference is
**-5.1 to +48.9 points**, which includes zero. The same interval-overlap rule
that makes the model-versus-baseline comparison a tie also prevents calling the
drop proven.

This is reported on the page rather than smoothed over. The conclusion it
supports is not "performance fell by a quarter" but the stronger and simpler
one: at 15 training events, the backtest never had the precision to support an
"80%" claim at all.

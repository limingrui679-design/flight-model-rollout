# How much did a tie decide?

In January 2025, airport quotas gave the challenger **32 more verified delays** than the baseline. The baseline had to distribute **1,471 of 1,897 alerts** among flights tied at the cutoff. Giving each tied flight an equal chance reduces the expected lead to **23.50**. The seven-day interval for the lead per 100 alerts then crosses zero. The larger fourth-quarter lead survives the same check.

[Aggregate results](results.json) · [Frozen comparison](../README.md) · [BTS sources and filters](../../../data/README.md) · [Q4 sources](../../../data/q4/sources.json) · [January sources](../../../data/january-2025/sources.json)

## Keep the dates fixed or change them?

**Keep the same flights and vary only the order of ties.** January’s quota result favors the challenger in 99.13% of uniform draws. The middle 95% of the distribution runs from +5 to +43 verified delays. These probabilities describe a tie rule applied to this roster. They say nothing about the chance of winning next month.

**Average over ties first, then resample service dates.** January’s quota advantage falls from 1.69 to 1.24 verified delays per 100 slots. Its seven-day interval moves from [0.27, 3.11] to [−0.21, 2.82]. One-day and fourteen-day blocks give [−0.83, 3.30] and [0.15, 2.34]. With only 31 dates, the result depends on how many adjacent days travel together.

| Period and allocation | Slots | Fixed lead | Mean lead over ties | Tie-only 95% range, counts | Seven-day interval after averaging, per 100 slots |
|---|---:|---:|---:|---:|---:|
| Q4 2024, airport quotas | 6,331 | +258 | +274.70 | +237 to +312 | +2.13 to +7.07 |
| Q4 2024, pooled | 6,331 | −52 | −55.89 | −70 to −41 | −4.69 to +2.98 |
| January 2025, airport quotas | 1,897 | +32 | +23.50 | +5 to +43 | −0.21 to +2.82 |
| January 2025, pooled | 1,897 | −112 | −108.81 | −116 to −101 | −7.85 to −3.73 |

A positive lead means the challenger identified more completed flights arriving at least 15 minutes late. The difference between quota and pooled leads remains positive after averaging over ties. The seven-day interval is [2.91, 7.92] per 100 slots in Q4 and [4.62, 9.45] in January. Both comparisons use the same resampled dates. The two allocation rules share flights, so the analysis reports their tie distributions separately.

## Calculation

1. Preserve the original 63,778 Q4 and 19,131 January scheduled flights, frozen ten-decimal scores and deterministic SHA-256 ordering. The primary daily budget is 10%, rounded down. Compare a pooled queue with airport quotas proportional to scheduled traffic, assigning remaining slots by largest remainder and airport code. A cell is a date for pooling or a date and origin for quotas.
2. Include everyone strictly above the cutoff. If a tie splits at the boundary, give each of its *t* flights probability *k/t* for the *k* remaining slots. In January 170 of 186 airport-days split a baseline tie, covering 2,695 candidate flights. No challenger tie split at any tested cutoff. The script stops if that condition changes.
3. For *h* verified delays in a split tie, the number of subsets with *j* hits is **C(h, j) × C(t − h, k − j)**. Subtract these hits from the challenger’s hits minus mandatory baseline hits. Convolve integer counts across independent cells and check the rational mean against the inclusion probabilities. Quantiles use the first count where the cumulative probability reaches 2.5%, 50% or 97.5%. Extremely small tails can round a displayed probability to 1. The JSON reports both tails separately.
4. For date uncertainty, use 10,000 paired circular moving-block replicates within each period, with seed 20241212 plus block length. Wrap at the end and trim the last block. Divide the sum of paired daily leads by the sum of sampled daily slots. Both estimands share date draws. The tie-averaged estimate uses expected hits on every date without adding a second random permutation.
5. Cancellations and diversions compete for slots. For a broader disruption outcome, add the negative or positive differences in inclusion probabilities on incomplete flights to the verified lead. The same flight has one unresolved outcome across rules. This gives January quota bounds of [−17.36, +63.44] after averaging and [−7, +73] with the original ordering. These are sensitivity bounds on a different outcome.

The [results](results.json) also include separate October, November and December estimates at 10% and repeat Q4 and January at 5% and 20%. These comparisons are retrospective. With seven-day blocks the 20% January quota interval stays positive after averaging, while the 5% interval crosses zero. [Vary the budget](https://flight-rollout.limingrui2.chatgpt.site/?test=8.0) or [hold dates fixed](https://flight-rollout.limingrui2.chatgpt.site/?test=11.0).

## Reproduce

Run from the repository root with Python 3.10+ and NumPy. No network is needed.

```sh
python -B product/validation/boundary/test_boundary.py
python -B product/validation/boundary/boundary.py --check
```

The first command enumerates small rosters and incomplete outcomes, checks capacity conservation and tests the two sources of variation separately. The second verifies SHA-256 hashes, rebuilds the results from the original ledger, January schedule and frozen model, and checks every original 10% comparison. Use `--write` only to regenerate this folder’s JSON. The original results remain unchanged.

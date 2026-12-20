# What did a cautious rollout leave on the table?

A risk manager could insist on two positive historical blocks before changing an airport's model. That screen admitted only San Francisco. It caught **96 additional delays** in the last quarter of 2025, while a network-wide change caught **480**. The conservative rule missed a large reversal at Los Angeles. Its candidate lost 34 hits in April–June, gained 16 in July–August and gained 190 in October–December. Atlanta still favored the incumbent by 23 in the final quarter.

All four choices receive the same 9,612 alerts for 96,563 scheduled departures. The incumbent found 3,035 verified delays of 15 minutes or more.

| Airports switched | Hits | Change | Incomplete-label bounds | Paired change per 100 slots and 95% range | Change over 16 tie orders |
| --- | ---: | ---: | ---: | ---: | ---: |
| All nine | 3,515 | +480 | +350 to +597 | +4.99 [2.36, 7.54] | +408 to +488 |
| DEN, JFK, SFO on total past gain | 3,281 | +246 | +216 to +277 | +2.56 [1.88, 3.29] | +209 to +246 |
| SFO on two positive lower bounds | 3,131 | +96 | +90 to +104 | +1.00 [0.66, 1.33] | +87 to +102 |

The first four comparison columns use the original hash order. The last column reselects the airports for every alternative order. All gains are relative to that order's own incumbent. It would take more periods to establish which strategy usually wins.

## Where each source of uncertainty enters

1. [Selection plan](PLAN.md). Keep the original January scoring implementation for every flight, including its seasonal encoding. The nine-airport queue shares 10% of the scheduled roster each day, rounded down. Allocate by origin using largest remainders before any model choice. Three origins (LAX, MCO and SEA) are outside the original six. The two historical blocks set the rollout. September is withheld. BTS records are final archives, so the gap approximates reporting delay without claiming a historical release time.
2. For each origin, the lower bound subtracts incomplete outcomes flagged only by the incumbent. The upper bound adds those flagged only by the challenger. Shared flags cancel. Both are deterministic sensitivity endpoints. Keep all 92 dates and all nine airports together within each resampled day. Take the 2.5th and 97.5th percentiles of 10,000 seven-day circular block draws, redividing by drawn capacity. This measures date variation conditional on the selected policy. The 16 orders probe tie dependence separately.
3. The replay measures detection. Effects on travelers or airport operations require a different design. The nine airports share one quota pool here. Earlier schedule matching used separate pools, so their alert totals differ.

[Results for each tie order](results.json) · [Daily origin ledger](ledger.csv.gz) · [US DOT BTS](https://www.transtats.bts.gov/ONTIME/) · [All eight monthly archives, counts and SHA-256](sources.json)

```sh
python -m pip install -r comparisons/requirements.txt
python -m comparisons.rollout_gate.audit
python -m comparisons.rollout_gate.prepare --cache .cache/gate
```

The first command after installation replays the compressed ledger offline. The final one recreates every row from raw monthly ZIPs and the committed scorer. Order zero uses the original tie rule. Differences between seeds come solely from the ordering of equal scores.

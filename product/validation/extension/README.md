# Does matching the flight schedule change the model verdict?

Under a pooled queue, the gap between the three new origins and the original six was **+4.00 delays per 100 alerts** in April–June 2025. Balancing the candidate schedules changed it to **−1.56**. In the July–September repeat, the gap changed from +4.28 to +0.37. Both matched 95% intervals include zero. The challenger still found fewer documented delays under pooling in both groups, in both quarters.

## Same alert capacity on the same distribution

- Use US DOT [BTS Reporting Carrier On-Time Performance](https://www.transtats.bts.gov/ONTIME/), April–September 2025. Compare ATL, ORD, DFW, DEN, JFK and SFO with LAX, MCO and SEA. Keep all nine destinations. The original January weights, feature function, clock handling, disposition rules and queue tie breaks come from the [frozen evaluation](../run.py). The [loader](../replication/experiment.py) and new script pin all six ZIP digests. The audit reproduces the 99,854 Q2 records and the unmatched pooled changes of −980 and −376 before reporting matched results.
- For each service date, destination and three-hour band of scheduled local departures, retain as many flights from each group as the smaller cell contains. A hash of the flight key decides which records remain, independent of scores and outcomes. This gives exactly equal cell weights on the common support. Each group has 32,587 Q2 and 32,729 Q3 candidates after matching. The treatment of sparse routes is part of the estimand. It changes which flights receive alerts.
- Allocate the same floor of 10% of daily slots in each group, once by pooled ranking and once with proportional origin quotas. Both models receive 3,215 Q2 and 3,224 Q3 slots per group. Count verified arrivals at least 15 minutes late. Incomplete outcomes still compete. Lower and upper bounds assign unknown outcomes where they most hurt or help the challenger. Shared selections cancel.
- Compare challenger minus incumbent hits per 100 slots within group. Subtract the original group's change from the new group's change. Resample both groups with the same service dates in 10,000 circular moving-block draws of seven days, conditional on these schedules and scores. The 95% intervals for this difference in changes are [−4.79, 1.56] and [−4.79, 5.70]. Repeat with four more matching seeds and with one- and six-hour bands. All estimates are in [results.json](results.json). The airport-quota intervals for the four within-group changes all cross zero.

The matched estimates concern the overlapping schedules. Origin, carrier, flight duration and network disruptions can still vary. Reporting all these contrasts limits how much of a geographic explanation the replay can support. No passenger received an alert in this study.

## Reproduce

Use Python 3.10+, NumPy and pandas from the flight-model-rollout repository. Run from this directory.

```sh
python3 -B experiment.py --root ../../.. --check
```

Add `--cache PATH` for offline replay with the six original ZIPs named `4.zip` through `9.zip`. The command downloads any missing archives from BTS. See [design.txt](design.txt) for the analysis choices. Daily audit rows list the two groups in original/new order. Each vector contains slots, pooled incumbent and challenger hits, quota incumbent and challenger hits, then unverified incumbent-only and challenger-only counts under pooling and quotas.

Use the same cache when resuming. The [shared monthly reader](../replication/README.md#reproduce) retries interrupted downloads and saves only verified archives.

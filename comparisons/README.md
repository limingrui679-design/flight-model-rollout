# Reference comparison

Scikit-learn’s Brier score is recomputed from the archived service responses in the summer and Q4 evaluations. A second calculation from paired squared residuals checks the same observations. The table then groups each stream by predicted probability.

[Measured comparison](results.csv) · [Implementation](benchmark.py)

## Result

The summer and Q4 samples contain 86,582 and 63,226 completed flights respectively. In the independent Q4 challenger’s lowest band, 8,348 flights had 4.0% average predicted risk and 13.5% observed delays.

The new probability-band view gives a handoff engineer a concrete place to investigate miscalibration. Counts, predicted risks and realised risks accompany the aggregate Brier result, including low-population bins.

## Reproduce

The Q4 challenger in this comparison is the revised version. Cancellations and diversions follow the original completed-flight denominator. The recorded service runs are retrospective replays.

Install the reference environment with `python -m pip install -r comparisons/requirements.txt`. From the repository root, run `python -m comparisons.check`. The command recomputes every row of the public comparison.

[Upstream project](https://github.com/scikit-learn/scikit-learn) · [Upstream source snapshot inspected](https://github.com/scikit-learn/scikit-learn/tree/9fc8a9773da00e68b58521dd209c7feb32eaddd6)

### Which forecast should trigger a delay alert?

Rebuild the [published results](alert-cost.csv) from the repository root.

```sh
python -m comparisons.alert_cost
```

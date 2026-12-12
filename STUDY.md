<h1 align="center">Flight Model Rollout</h1>

<p align="center"><a href="https://limingrui679-design.github.io/flight-model-rollout/"><strong>Open the results explorer</strong></a> · <a href="comparisons/README.md">Reference comparison</a> · <a href=".github/workflows/verify.yml">Verification</a></p>

A release team must decide whether to activate a new delay model before all of yesterday's flights have arrived. This repository provides a runnable prediction service, an airport-by-airport release policy and a point-in-time replay using 2024 U.S. Bureau of Transportation Statistics records. Each daily review sees only labels that would have reached a simulated airline feed by that review.

**The strongest decision was to keep the simple model available.** On 63,226 completed flights in the independent fourth-quarter comparison, a revised model improved Brier score from 0.2381 to 0.1874. The airport/time-of-day baseline still scored 0.1493. A gated rollout scored 0.1491 and issued 5.03 false alerts per 100 completed flights, compared with 3.44 for the baseline. Lower Brier values indicate better probability forecasts.

![O'Hare challenger exposure in the fourth-quarter replay and deliberately impaired scenario](confirmation/results/ord-rollout.png)

The Q4 loss table includes two constant actions on the same 63,226 completed flights over 92 dates. At a missed-delay cost twice the false-alert cost, the lowest observed loss came from issuing no alerts (35.74 units per 100 flights), compared with 38.41 for the baseline and 42.29 for the challenger. At a ratio of four, the challenger scored 68.03 against 71.48 for no alerts and 82.13 for alerting on all flights. These are scenario losses under specified costs. [Constant actions in the delay-alert cost comparison](comparisons/alert-cost.csv)

## How the challenger earned or lost traffic

| Observed period | Completed flights | Baseline Brier | Immediate challenger | Staged rollout |
|---|---:|---:|---:|---:|
| June–September, original challenger | 86,582 | 0.1890 | 0.2855 | 0.1903 |
| October–December, revised challenger | 63,226 | 0.1493 | 0.1874 | 0.1491 |

The initial model fit annual calendar terms using four months of training. We removed the two annual terms, refit on exactly the same training rows, and recorded the change before retrieving fourth-quarter outcomes. On the same later flights the revised-minus-original Brier difference was **−0.0507**, with a date-cluster 95% interval of **−0.0629 to −0.0391**. Geography mattered: at the unseen San Francisco origin the revised model scored 0.3478 versus 0.1529 for the historical fallback. It received zero fourth-quarter flights under the staged policy. [Registered revision](CONFIRMATION.md) · [Matched-model comparison](confirmation/results/matched-models.json)

In a separate **deliberately injected** Chicago O’Hare incident, 30-minute reporting latency led to a rollback after 24 hours and 121 altered predictions served. With a one-day reporting lag, rollback took 48 hours and 233 altered predictions were served. Historical results and incident results have separate output records. A simultaneous adverse signal also occurred in the ordinary November replay; the first alarm unique to the injected trace arrived after 48 hours at the 30-minute lag.

## Which forecast should trigger a delay alert?

The out-of-time replay assigns a cost to missing a delay relative to a false alert, then applies the same corresponding probability threshold to the frozen baseline, challenger and served forecasts. Resampling whole flight dates in pairs preserves the common traffic exposure across policies.

On 63,226 completed flights over 92 dates, at equal costs the challenger incurred 6.02 additional cost units per 100 flights versus the baseline. When a missed delay cost four false alerts, the challenger saved 2.72 units per 100 flights (paired 95% interval 1.21–4.10 saved). At a nine-to-one cost ratio its loss again exceeded the baseline. These scenarios use observed delays and hypothetical alert costs. [All thresholds and policies](comparisons/alert-cost.csv) · [Decision-loss replay](comparisons/alert_cost.py)

## Run the service

```sh
python -m pip install -r requirements.txt
python -m flight_rollout.service --port 8765
```

```sh
curl -s http://127.0.0.1:8765/health
curl -s http://127.0.0.1:8765/predict -H 'Content-Type: application/json' \
  -d '{"carrier":"UA","origin":"ORD","destination":"LAX","hour":9,"minute":30,"weekday":5,"month":11,"scheduled_minutes":260}'
curl -s http://127.0.0.1:8765/route -H 'Content-Type: application/json' \
  -d '{"flight_id":"example-leg","review_date":"2024-11-15","schedule":{"carrier":"UA","origin":"ORD","destination":"LAX","hour":9,"minute":30,"weekday":5,"month":11,"scheduled_minutes":260}}'
```

`/predict` returns baseline and challenger probabilities from scheduled information. `/route` also returns the model selected by the archived, ordinary fourth-quarter gate and stable flight assignment. `make verify` independently reconstructs outcomes, gates and scores and exercises both HTTP endpoints. `make reproduce` refits both models and rebuilds all twelve release scenarios. [Team handoff and monitoring](HANDOFF.md) · [Source and clock definitions](data/README.md) · [Verification criteria](QUALITY.md)

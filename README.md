# Flight Model Rollout

**[Live Demo · Release desk](https://flight-rollout.limingrui2.chatgpt.site/#release)**  ·  [Source](product/public/)  ·  [Architecture & walkthrough](product/README.md)  ·  [Test runs](https://github.com/limingrui679-design/flight-model-rollout/actions/workflows/product.yml)

Divide a fixed number of daily alerts across six airports. Reveal the delays and trace which flights changed sides.

[Limit rollout to three airports](https://flight-rollout.limingrui2.chatgpt.site/?view=launch#release). A nine-airport replay finds 246 additional verified delays when choosing on historical hits. Optimising for the worst earlier block gains 96 at the same alert budget.

<details>
<summary>Preview on desktop and mobile</summary>

[![Flight Model Rollout · Release desk on desktop](product/screens/desktop.png)](https://flight-rollout.limingrui2.chatgpt.site/#release)

[Mobile view](product/screens/mobile.png) · [Reproduce these results](product/README.md#verification)

</details>

A flight-operations desk can flag only a fraction of tomorrow's schedule. Should it pool alert slots across airports or reserve a share for each origin? This project compares frozen delay forecasts on **63,778 scheduled flights**, alongside a runnable model service and point-in-time release gates. [Open the alert desk →](https://limingrui679-design.github.io/flight-model-rollout/)

[![Delays captured under two equal-budget allocation rules. The challenger catches 1,435 delays under a shared budget and 1,716 using airport quotas.](comparisons/alert-capacity.png)](https://limingrui679-design.github.io/flight-model-rollout/)

## A model ranking can change with the alert desk

Ten percent of each day's schedule provided **6,331 alert slots over 92 days**. With one common queue the baseline caught 1,487 delays against the challenger's 1,435. Reserving slots by each origin's traffic changed the comparison. The challenger caught **1,716** delays and the baseline caught **1,458**. Their paired difference was **+4.08 delays per 100 slots**, with a date-bootstrap 95% interval of **+2.37 to +5.89**. [All capacities, allocations and controls](comparisons/alert-capacity.csv)

| 10% daily capacity | Captured delays | False alerts | Selected flights without completed labels |
| --- | ---: | ---: | ---: |
| Baseline, shared queue | 1,487 | 4,751 | 93 |
| Challenger, shared queue | 1,435 | 4,844 | 52 |
| Baseline, airport quotas | 1,458 | 4,803 | 70 |
| Challenger, airport quotas | 1,716 | 4,557 | 58 |

The replay allocates slots before using completion status. Both models rank the same scheduled flights. A deterministic shuffled ranking supplies a control. Outcomes are recorded arrivals; queue capacity is a planning scenario. [Decision implementation](comparisons/alert_capacity.py) · [Confirmation design](CONFIRMATION.md)

## Which swapped alerts change the decision?

At 10% capacity the two models shared 1,827 of 6,331 airport-quota flags. Among their other selections, the challenger found 1,182 completed delays and the baseline found 924. Counting incomplete operations as potential disruptions gives a net range of +209 to +295 under airport quotas, compared with −133 to −12 under a pooled queue. On the next 19,131 scheduled flights (January 2025), the same airport-quota rule found 32 additional verified delays, with broader disruption bounds of −7 to +73. [January archive and extraction](data/january-2025/) · [Inspect the comparison](https://limingrui679-design.github.io/flight-model-rollout/#decision-audit) · [Reproduce](comparisons/queue_disagreement.py)

## How much caution should an airport require?

At nine airports, requiring two positive lower bounds before a switch added 96 verified delays to the baseline in October–December 2025. A network-wide switch added 480 at the same daily budget. [See where the cautious rule missed a reversal and compare 16 tie orders](comparisons/rollout_gate/).

## Deploy and reproduce

```sh
python -m pip install -r requirements.txt
make verify
python -m flight_rollout.service --port 8765
```

The original experiment compares immediate activation with a staged, airport-specific rollout and a fixed airport/time baseline. A fourth-quarter model revision reduced the challenger's Brier score from 0.2381 to 0.1874. The historical fallback achieved 0.1493. [Full study and API examples](STUDY.md) · [Model scorecards](https://limingrui679-design.github.io/flight-model-rollout/scorecards/) · [BTS source and clocks](data/README.md)

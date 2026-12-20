# Flight Model Rollout · Interactive edition

[Release desk](https://flight-rollout.limingrui2.chatgpt.site/#release)  ·  [Alert ledger](https://flight-rollout.limingrui2.chatgpt.site/#audit)  ·  [Calibration](https://flight-rollout.limingrui2.chatgpt.site/#calibration)

Divide a fixed number of daily alerts across six airports. Reveal the delays and trace which flights changed sides.

**When the cutoff is tied.** Giving each tied flight an equal chance reduces the January quota advantage from 32 verified delays to an expected 23.50. The seven-day interval now crosses zero. Q4 remains positive. [Compare the rules](https://flight-rollout.limingrui2.chatgpt.site/?test=5.0) · [Explore block length](https://flight-rollout.limingrui2.chatgpt.site/?test=7.0) · [Reproduce the tie experiment](validation/boundary/).

[![Release desk · desktop screenshot](screens/desktop.png)](https://flight-rollout.limingrui2.chatgpt.site/#release)

## Which airports should switch first?

[Allow three switches](https://flight-rollout.limingrui2.chatgpt.site/?view=launch#release) · [Require a nonnegative result at each airport](https://flight-rollout.limingrui2.chatgpt.site/?view=launch&budget=3&rule=each&seed=0#release) · [Inspect the nine-airport ledger](https://github.com/limingrui679-design/flight-model-rollout/tree/7ef616a0d592d7f7ce8c3893e41fec708731075a/comparisons/rollout_gate)

The historical hit rule chose DEN, JFK and SFO. They found 246 more verified delays in October–December 2025 using the same 9,612 alerts. Protecting the worst historical block picked SFO alone and gained 96. The airport-by-airport safeguard produced the same decisions at every cap. The extra safeguard was redundant in this sample.

| Limit | Selected on past hits | Worst historical change per 100 slots | Q4 change | Q4 incomplete-outcome bounds | Best Q4 change in hindsight |
|---:|---|---:|---:|---:|---:|
| 1 | SFO | +0.32 | +96 | +90 to +104 | +190 |
| 2 | JFK, SFO | −0.09 | +130 | +107 to +152 | +306 |
| 3 | DEN, JFK, SFO | −0.19 | +246 | +216 to +277 | +402 |

**Selection.** Compare every subset of nine origins, including no switches. Fit on April–June and July–August, then leave September out. A switch means using the candidate ranking for that airport at its existing daily quota. The earlier six-airport experiment on the main desk uses a separate roster.

* Past hits maximises the verified gain over both blocks using the original tie order.
* Worst block maximises the smallest gain per 100 network slots over two blocks and 16 deterministic tie orders. For the lower endpoint, debit every unknown flagged only by the incumbent. The upper endpoint credits the candidate's unmatched unknowns. Shared alerts cancel.
* Each airport adds a constraint that every switched origin must have a nonnegative lower endpoint in each block and order. Equal objectives favour higher historical hits, fewer switches, then alphabetical order. The original tie order sets the secondary hit total.

**Evaluation.** Freeze the set before opening the 96,563 Q4 departures. The tie selector changes Q4 scoring alone. At a cap of three, the past-hit plan gains 209–246 across the 16 orders. Hindsight sums the largest positive verified changes at the same cap after observing Q4. These are sensitivity checks on one roster. [BTS inputs](https://github.com/limingrui679-design/flight-model-rollout/tree/7ef616a0d592d7f7ce8c3893e41fec708731075a/comparisons/rollout_gate/sources.json) and the [original analysis plan](https://github.com/limingrui679-design/flight-model-rollout/tree/7ef616a0d592d7f7ce8c3893e41fec708731075a/comparisons/rollout_gate/PLAN.md) describe the schedule and the reporting-delay approximation.

**View rows** opens the comparison table. **Export CSV** downloads these values. **Share view** opens a link with the current choices. From `product/`, `python3 -I -B -S decisions/check.py` regenerates the data in memory. `node decisions/independent.mjs` repeats the calculation independently. `npm test` also runs the [boundary tests](decisions/edge_cases.py). Use Python 3.11+ and Node 22.

[![Comparison with the starting settings](screens/decisions.png)](https://flight-rollout.limingrui2.chatgpt.site/?view=launch#release)

## Try it

Use 10% daily capacity in the Q4 replay. With the same 6,331 alert slots, the challenger captures 258 additional delays under airport quotas and 52 fewer under one pooled queue. Inspect the alert ledger to see which flights account for the reversal.

The counts describe alternative alert allocations on historical forecasts. Delays captured measure selection performance. The experiment leaves actual aircraft operations unchanged.

<details>
<summary>Mobile view</summary>

<a href="https://flight-rollout.limingrui2.chatgpt.site/#release"><img src="screens/mobile.png" alt="Release desk on a phone" width="315"></a>

</details>

## Architecture

```mermaid
flowchart TD
  A["Eight months of flight forecasts"] --> B["Set capacity and rollout policy"]
  B --> C["Match selected flights to delayed labels"]
  C --> D["Audit changed alerts and calibration"]
  D --> E["Save locally, compare runs or export JSON"]
```

| Component | Responsibility |
| --- | --- |
| [Release manifest](release.json) | Maps each experiment to its research revision and records SHA-256 for every publicly served file. |
| [Engine](public/flight.js) | Runs the calculations used in the experiment. |
| [Screen logic](public/app.js) | Maps input and scenario selections to the results shown on screen. |
| [Browser controls](public/studio.js) | Handles navigation, reset, local run history, comparisons, source links and export. |
| [Interaction tests](exercise.cjs) | Exercises this product’s controls and checks exported values. |

Open the [entry view](https://flight-rollout.limingrui2.chatgpt.site/#release) and change one setting. Use **Save** to keep a run in this browser, then **Compare** to inspect a second configuration. **Export report** downloads settings, results and research revisions. The header’s **GitHub** link follows the active experiment.

## Verification

Tests scan 171,038 flights over 245 days, match 48 archived comparisons and run 42 calibration and exposure checks. Replaying January with rollback on day one must reduce the challenger difference to zero.

[Algorithm checks](test.mjs) · [Technical notes](METHODS.md) · [Browser checks](browser.cjs) · [GitHub Actions](https://github.com/limingrui679-design/flight-model-rollout/actions/workflows/product.yml)

From the repository root, start the app with the Python standard library. Serve the public directory only.

```sh
python3 -m http.server 8080 --bind 127.0.0.1 --directory product/public
```

Open [the local experiment](http://127.0.0.1:8080/#release). The static site runs without an application server. For verification use Node.js 22 or later and Chrome in a separate terminal.

```sh
cd product
npm test
npm ci --ignore-scripts --no-audit --no-fund
npm run test:browser
```

`npm test` works offline with the checked-in references. Browser tests launch a temporary loopback server, check five widths from 320 to 1,440 pixels and open each tab in a fresh 414-pixel context. They exercise exports, saved runs and repository links. The [workflow](../.github/workflows/product.yml) runs on pull requests and pushes to `main`. Run `npm run verify:live` after deployment to repeat the browser checks and compare every published file with this snapshot.

## Rebuild the research inputs

The full release is already in [public/](public/). To regenerate research data, run `python3 restore.py` from this directory in a clean working copy. It checks out the revisions below into the ignored `.inputs/` directory, using the local Git object store when possible. Additional repositories or missing revisions require access to GitHub.

- [flight-model-rollout at `7e5a7804`](https://github.com/limingrui679-design/flight-model-rollout/tree/7e5a78044f94c179537437f21494b469e6791501)

Run `python3 -B build.py` with Python 3.11+ to regenerate the monthly ledgers and verify their original row order.

Review any regenerated data and reference changes before running `npm run record`. Rerun both local checks before publishing the contents of `public/`. The checksum file identifies the release under test. Updating it does not publish a site.

## How to compare runs

Save a baseline in the relevant view, change one input and open **Compare**. Each saved column shows current minus saved for eligible measurements. Percentages use percentage points. A change in the comparison scope suppresses the arithmetic while retaining both observations. The exported JSON includes the reading guide, the relevant input changes and the signed differences.

- **Does the new model spend the same number of alerts?** Save a revealed run, change the rollout and keep daily capacity fixed. Compare slots as well as extra delayed flights flagged. The replay leaves actual delays unchanged.
- **Who moved into the queue?** Keep the dates and alert budget fixed. Check both added and removed flights. Count a gained hit only after accounting for the flight displaced from the queue.
- **Do better probabilities pick better alerts?** Compare Brier scores with extra hits at the same capacity. Calibration and the ranking near a fixed cutoff answer different questions.

## Where does a better ranking pay off?

In the fourth quarter, airport quotas let the challenger flag 258 more delayed flights than the baseline. Pool the same 6,331 slots and it flags 52 fewer.

[Open the comparison](https://flight-rollout.limingrui2.chatgpt.site/?study=airport-quotas) · [Data and method](validation/README.md) · [Recomputed results](validation/results.json)

### Reopen a rollout alongside its evidence

Set the release and rollback dates, change an airport share and choose the queue rule. Open **Study** and select **Copy chart and run link**. The link restores the chart and its reference line. Close the chart to inspect the saved rollout, including the active tab, airport settings, date range and outcome visibility. This lets a reviewer compare an exploratory run against the fixed historical benchmark. The chart always reports the original benchmark conditions.

**Compare → Copy run link** shares just the current scenario. Saved runs stay in this browser. Invalid settings revert to the original example.

## Does the queue effect travel to three new origins?

Across 99,854 Q2 2025 departures, the challenger missed about 15 more delays per 100 alerts at the original airports and 11 more at the new ones under pooling. With quotas, both intervals included zero.

For each group and day, both scorers ranked the same flights for 10% of departures, rounded down. The quota queue splits capacity by traffic. The pooled queue ranks all departures together. Intervals resample consecutive seven-day blocks 10,000 times.

The two groups have different route mixes. Unresolved arrivals stay in the queues. Their best and worst cases are in the results file.

[Compare the results](https://flight-rollout.limingrui2.chatgpt.site/?replica=0.0) · [Reproduce the check](validation/replication/README.md) · [Aggregate results](validation/replication/results.json)

## Does matching the flight schedule change the model verdict?

With dates, destinations and time bands balanced, pooling lost 6.85 to 9.49 verified delays per 100 alerts in all four groups. Under airport quotas, all four intervals include zero. Neither quarter resolves a geographic difference.

Match date, destination and local three-hour departure band before ranking. Each group gets the same daily alert budget. Keep January scores frozen through Q2 and Q3 2025. Compare pooling to origin quotas. Intervals resample paired seven-day blocks.

Matching aligns schedules. Carriers, route lengths and airports still differ. Delays are observed outcomes in a replay, not effects of sending an alert.

[Explore all 5 comparisons](https://flight-rollout.limingrui2.chatgpt.site/?test=0.0) · [Run the experiment](validation/extension/README.md) · [Inspect the results](validation/extension/results.json)

Run `python3 product/validation/extension/views.py --check` from the repository root with Python 3.11+ to compare every chart with the checked results. Omit `--check` to rebuild the views.

## Checking the published response

Run `npm run verify:live` in this directory. The browser report records both the source SHA-256 and the SHA-256 received over HTTPS for every file. Local checks always require exact bytes. The hosting service can add a script immediately before the final closing body tag of a live HTML page. The checker verifies both surrounding byte ranges and pins the 1,114-byte script template, allowing only its request identifier and timestamp to vary. A changed template, a shifted insertion or any other difference fails verification.

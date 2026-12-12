# Does the quota advantage survive a run of difficult days?

The Q4 airport-quota result varies across months. At the same 10% daily capacity the revised model captures 1.18, 6.73 and 4.51 extra completed delays per 100 slots in October, November and December. October's interval spans zero. The full quarter estimate is +4.08 [1.65, 7.11] with quotas and −0.82 [−4.70, 3.08] with pooling. The difference between those contrasts is +4.90 [2.62, 7.45] per 100 slots. This interaction uses all four queues on the same days.

January 2025 has a smaller quota gain of 32 completed delays across 1,897 slots, or +1.69 [0.27, 3.11]. Treat that month cautiously. A one-day block gives [−0.38, 3.76], and if incomplete operations could be disruptions, the paired count difference can range from −7 to +73.

## Design and scope

Use NumPy and the standard library. The source repository documents the sampled US BTS schedules. Inputs are its frozen Q4 score ledger, confirmation model and January schedule. The January scorer independently rebuilds the model's schedule-only features. Floor 10% of each service date's scheduled roster, rank with the source SHA-256 tie-break, and apportion origin quotas by largest remainder. All statuses compete. Compare against verified arrival delays of at least 15 minutes only after queues are fixed. Incomplete flights common to both rankings cancel from the disruption bounds. Every hits pair lists baseline, then challenger.

Resample 10,000 paired circular moving-block replicates within each named period, using seven consecutive service dates per block and clipping the last block to length. Wraparound gives each date equal expected weight while introducing an artificial endpoint adjacency. Within each draw divide the sum of differences by total sampled slots. Report 2.5th and 97.5th percentiles, plus one- and fourteen-day sensitivity for Q4 and January. Monthly intervals are exploratory, especially with only four to five weekly blocks. These are historical comparisons of selection, with no estimated change in actual delays.

## Reproduction

Use a local checkout of [limingrui679-design/flight-model-rollout at efdd75cc](https://github.com/limingrui679-design/flight-model-rollout/tree/efdd75ccf957637186937f7243dc2b7b6817bad9) as the input directory. From this study's directory, run the following commands with Python 3.9 or later.

```sh
python3 run.py /path/to/flight-model-rollout --write
python3 run.py /path/to/flight-model-rollout
```

The first command regenerates `results.json` alongside the script. The second checks the calculations against the saved results without writing. The script pins every input with SHA-256. The checkout may be newer if its input bytes match.

### Inspect the published figures

[Open the interactive study](https://flight-rollout.limingrui2.chatgpt.site/?study=airport-quotas). The target control changes the decision threshold on a fixed comparison. The values in the table and downloaded chart use the same rows. From this directory, run `python3 figures.py --check` to compare computed results with the published panels. Run `node cover.mjs preview.png` with Chrome installed after installing the product’s pinned Playwright dependency to render the social preview. The readout uses the same numeric data as the study. The main experiment retains its own settings when the study closes.

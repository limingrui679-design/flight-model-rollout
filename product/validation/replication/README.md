# Replaying the same alert policy in a different quarter

Lock the January scoring rule and daily budget. Change the calendar and departure airports. Across 99,854 eligible departures in April–June 2025, the challenger lost 42 late arrivals under quotas and 980 under pooling at the original six origins. For LAX, MCO and SEA it lost 23 and 376. In both groups, the quota interval includes zero. Pooling produced a sharper loss.

## How to read the comparison

The [design record](design.txt) fixes the two populations and allocation rules. The same nine destinations apply to both. These are separate queues, each with floor(10% of that day's departures) slots. Origin quotas use largest remainders. Incomplete arrivals compete for slots. The primary outcome counts verified delays of 15 minutes or more, excluding unverified outcomes from the hits. Paired disruption bounds assign the unknown outcomes that would most help or hurt the challenger. Overlap cancels.

The script repeats the original daily calculation and independently rebuilds the allocations and matched differences. Within each population, the moving-block procedure draws seven adjacent dates at a time, with circular wraparound, for 10,000 paired replicates. The ledger also reports one- and fourteen-day blocks. Treat the geographic comparison as descriptive because route mix differs. A schedule replay measures alert selection, with no operational intervention.

## Reproduce

From this directory with Python 3.10+, NumPy and pandas, run `python3 experiment.py --root ../../.. --check`. The command reads the repository's frozen model, feature functions and evaluation routine. It checks monthly SHA-256 digests before parsing. For offline use, place the original ZIP files in one folder as `4.zip`, `5.zip` and `6.zip` and add `--cache /path/to/folder`.

Source is the [US Bureau of Transportation Statistics, Reporting Carrier On-Time Performance](https://www.transtats.bts.gov/ONTIME/). The exact April–June 2025 archive URLs and digests are in [experiment.py](experiment.py).

The [matched-schedule replay](../extension/README.md) uses the same reader. With `--cache`, each missing month is checked against its published digest and then moved into the cache atomically. Interrupted transfers and transient HTTP failures get up to four attempts with one, two and four seconds between attempts. A digest mismatch stops the replay and preserves any existing file for inspection. Run `python3 -B test_download.py` to exercise short reads, retries, cache integrity and interrupted writes offline.

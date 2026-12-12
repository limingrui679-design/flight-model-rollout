# January 2025 transport holdout

The October–December benchmark ends on 31 December 2024. January is the next calendar month. We applied the same six departure airports, destination set, scheduling fields, frozen fourth-quarter model coefficients, scoring precision, daily quotas and tie-break rule. Each recorded flight appears in exactly one calendar month.

The official archive contains 539,747 scheduled U.S. flights. The route filter retains 19,131 distinct flight IDs, including 18,598 completed operations, 501 cancellations and 32 diversions. The broader disruption bounds treat the latter two categories as unresolved for this decision. The reported delay comparison counts only verified late completions.

[Official BTS January ZIP](https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2025_1.zip) · [Source checksum](sources.json) · [Extract coverage and decompressed checksum](coverage.json)

Save the archive as `raw/2025-01.zip` and run:

```sh
python -m comparisons.january_transfer --raw raw
python -m comparisons.queue_disagreement
```

# Releasing the model at a new airport

Predict when the flight is scheduled to depart. The client supplies eight schedule fields and can request both model probabilities in shadow. The outcome is arrival at least 15 minutes late. For the main replay, add 30 minutes to actual arrival before making its label available. Public BTS files are released monthly; this historical simulation supplies an explicitly assumed internal reporting delay.

1. At 00:00 UTC, collect the previous seven days of scheduled flights for that airport whose arrival labels have matured. Keep cancellations and diversions in the operational population counts. The gate needs 150 completed and labeled flights.
2. Calculate the paired difference in Brier score on those flights. At or below −0.001, the candidate can move from shadow to 25%, then 100%, with at least three days between promotions. At or above +0.005, roll an exposed candidate back to zero. A bad shadow model remains observable.
3. Use the stable hash of the flight identifier to assign traffic at the recorded share. Monitor the 0.35 alert threshold, false alerts per 100, coverage by airport and ten-bin calibration. New airports retain the historical band rate as their fallback while the challenger is observed.
4. In an incident, record the first gate with affected matured evidence, first rollback, and the first alarm unique to the damaged trace. The ordinary and incident replays can both roll back on the same day. Keep their subsequent trajectories and exposure counts for review.

**Decision for the next deployment.** Retain the simple baseline and use recorded gates when introducing the revised model. Fourth-quarter aggregate Brier was close for staged and baseline while staged routing incurred more false alerts. Financial consequences of alerts would require local cost data. The fixed threshold and simulated routing here support a release decision; field effects on passengers would need a prospective deployment.

**Latency and handoff.** A single local client measured 500 end-to-end requests after 25 warm-ups, with a median of 0.324 ms and a 95th percentile of 0.380 ms. The measurement includes the HTTP round trip on Apple Silicon and excludes initial model loading. `python -m tools.latency` repeats it on the current host. [Measured conditions](confirmation/artifacts/latency.json)

The primary and confirmation folders each contain a per-flight prediction ledger, daily gates and release summaries. The June and November incident drills deliberately change probabilities at ORD – historical arrival labels are identical in both arms. Look for `hours_to_incremental_alarm` to isolate a change beyond the ordinary replay.

# Internal release acceptance

| Ten-point criterion | Evidence |
|---|---|
| Provenance | All twelve source ZIPs checked against recorded SHA-256 checksums, with a projection ledger in each data directory |
| Information timing | UTC decisions, recorded arrival reconstruction, freeze cutoffs and three simulated label delays |
| Cohort integrity | Cancellations, diversions, empty labels, clock inconsistencies and new airports separated |
| Honest predictive comparison | Public simple rate and two models compared on identical fourth-quarter completed flights |
| Registered iteration | Revised hypothesis committed before pulling the independent fourth-quarter sources |
| Engineering portability | Frozen JSON classifier and standalone HTTP service, native-to-portable predictions verified on all May validation rows |
| Rollout and intervention | Twelve simulations, explicit per-airport exposure, recovery paths, control-trace comparison and false alerts |
| Independent verification | Vectorized reconstruction of every daily release gate and every served prediction in the primary lag setting |
| Decision uncertainty | Paired bootstrap over 92 dates, disaggregated airport comparisons, interval and point estimates |
| Reproduction and use | Complete retraining and replay, two Python versions, HTTP schema checks, staged routing and measured loopback service latency |

The cross-platform refit compares every flight ID, timestamp, label, baseline probability, assignment, release action and exposure count exactly. Fitted probability differences are printed and must stay within 0.00001 (0.001 percentage points). The native-to-JSON port of a given fit has a separate tolerance of 1e-11.

The independent Linux refit exposed solver-stopping differences in correlated route features. For each tested regularization strength a Newton refinement now solves the identical L2-penalised likelihood to a maximum absolute gradient below 2e-8, including liblinear's intercept penalty. Training rows, features, candidate selection and release rules retain their registered definitions. Across the 151,907 predictions made in the two periods, the refinement changed the earlier fits' probabilities by less than 0.00000023 and preserved every one of the 7,776 historical and incident gate decisions.

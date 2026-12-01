# Independent fourth-quarter confirmation

The registered June–September replay revealed a poor immediate challenger (Brier 0.28549 versus 0.18896 for the time-band baseline). Its learned annual sine and cosine terms extrapolate from a training window covering only January through April. The candidate and gate definitions in the primary period remain published, including the weaker result.

Before downloading or inspecting October–December observations, register one revision: remove the annual sine and cosine terms from the challenger. Keep the same training and validation rows, regularization grid, features other than those two terms, alert threshold, outcome clock and release gates. Freeze both model variants and the baseline. Evaluate all three on new October–December BTS flights at the same origins and destinations, including the unseen SFO origin. Keep travel month as an input validation field. Test the revised model's invariance to a change in month with the rest of the schedule fixed.

Begin new fourth-quarter staged rollouts in shadow. Prespecify a separate ORD probability-inversion drill beginning 15 November at 00:00 UTC. Compare natural and injected traces under 0-, 30- and 1,440-minute label delays. Report when a gate has actually seen a damaged label, whether the ordinary replay would also have raised the alarm, what share was exposed, and whether a rollback was possible. A shadow-only airport can detect a bad challenger while exposing nobody.

The final operating choice considers held-out log loss and Brier, alert burden, and airport-specific outcomes. All simulated release pathways share unchanged historical flight outcomes.

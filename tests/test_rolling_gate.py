import unittest

import pandas as pd

from comparisons.rollout_gate.audit import HERE, ORIGINS, check_ledger, choose


class RolloutTests(unittest.TestCase):
    def test_guard_requires_two_strict_bounds(self):
        a = pd.DataFrame(
            {"origin": ORIGINS, "candidate": 4, "base": 2, "base_unknown": 1}
        )
        b = a.copy()
        b.loc[0, "base_unknown"] = 2
        b.loc[1, "candidate"] = 0
        result = choose(a, b)
        self.assertNotIn(ORIGINS[0], result["two_blocks"])
        self.assertIn(ORIGINS[0], result["past_gain"])
        self.assertNotIn(ORIGINS[1], result["past_gain"])
        self.assertEqual(result["two_blocks"], list(ORIGINS[2:]))

    def test_primary_calendar(self):
        ledger = pd.read_csv(HERE / "ledger.csv.gz", parse_dates=["day"])
        check_ledger(ledger)
        primary = ledger[ledger.seed == 0]
        month = primary.day.dt.month
        gate = choose(primary[month <= 6], primary[month.between(7, 8)])
        self.assertEqual(gate["two_blocks"], ["SFO"])
        self.assertEqual(gate["past_gain"], ["DEN", "JFK", "SFO"])
        self.assertEqual(primary.loc[month >= 10, "slots"].sum(), 9612)
        ledger.loc[0, "slots"] += 1
        with self.assertRaises(ValueError):
            check_ledger(ledger)

    def test_exclusive_unknowns(self):
        ledger = pd.read_csv(HERE / "ledger.csv.gz", parse_dates=["day"])
        ledger.loc[0, "shared"] = ledger.loc[0, "slots"]
        ledger.loc[0, "candidate_unknown"] = 1
        with self.assertRaises(ValueError):
            check_ledger(ledger)

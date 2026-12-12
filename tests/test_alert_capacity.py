import unittest

from comparisons.alert_capacity import choose, quotas


class SlotTests(unittest.TestCase):
    def test_origins_share_capacity_and_outcomes_do_not_enter_ranking(self):
        rows = [
            {
                "origin": a,
                "flight_id": str(i),
                "tie": bytes([i]),
                "baseline": str(1 - i / 10),
            }
            for i, a in enumerate(("A", "A", "A", "B", "B"))
        ]
        self.assertEqual(quotas({"A": 3, "B": 2}, 2), {"A": 1, "B": 1})
        self.assertEqual(
            [r["flight_id"] for r in choose(rows, "baseline", 2, False)], ["0", "1"]
        )
        self.assertEqual(
            [r["flight_id"] for r in choose(rows, "baseline", 2, True)], ["0", "3"]
        )
        for r in rows:
            r["delay15"] = "1"
            r["status"] = "diverted"
        self.assertEqual(
            [r["flight_id"] for r in choose(rows, "baseline", 2, True)], ["0", "3"]
        )

    def test_quota_tie(self):
        self.assertEqual(quotas({"B": 1, "A": 1}, 1), {"B": 0, "A": 1})


class PublishedSlotTests(unittest.TestCase):
    def test_uniform_control_and_models_use_exact_daily_roster_capacity(self):
        import csv
        import gzip
        from collections import Counter
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        counts = Counter()
        delays = 0
        with gzip.open(root / "confirmation/results/predictions.csv.gz", "rt") as fp:
            for r in csv.DictReader(fp):
                counts[r["flight_id"].split("|", 1)[0]] += 1
                delays += r["status"] == "completed" and r["delay15"] == "1"
        with (root / "comparisons/alert-capacity.csv").open() as fp:
            results = list(csv.DictReader(fp))
        self.assertEqual(len(results), 18)
        for r in results:
            budget = sum(int(r["cap_percent"]) * n // 100 for n in counts.values())
            self.assertEqual(budget, int(r["alerts"]))
            self.assertEqual(
                budget, sum(int(r[k]) for k in ("hits", "false_alerts", "incomplete"))
            )
            self.assertEqual(delays, int(r["completed_delays"]))
            self.assertAlmostEqual(
                100 * int(r["hits"]) / delays, float(r["recall"]), places=3
            )

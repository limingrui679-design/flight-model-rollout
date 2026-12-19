"""Exhaustive checks on small rosters and invariants of the frozen replay."""

import itertools
import json
import random
import unittest
from collections import Counter
from fractions import Fraction

import boundary as b
import numpy as np


def choices(rows, count, model):
    """Brute force all subsets with the best summed score."""
    score = {fid: x[model] for _, x, _, fid in rows}
    values = {c: sum(score[i] for i in c) for c in itertools.combinations(score, count)}
    best = max(values.values())
    return [c for c, v in values.items() if v == best]


def deltas(baseline, challenger, labels):
    hits = sum(labels[i] == 1 for i in challenger)
    return [hits - sum(labels[i] == 1 for i in queue) for queue in baseline]


class BoundaryAudit(unittest.TestCase):
    def test_all_cutoffs_and_unknown_completions(self):
        rng = random.Random(482)
        for _ in range(48):
            n = rng.randint(1, 6)
            rows = [("X", (rng.randrange(3), i), rng.random(), i) for i in range(n)]
            labels = [rng.choice([None, 0, 1]) for _ in rows]
            missing = [i for i, v in enumerate(labels) if v is None]
            for slots in range(n + 1):
                base = choices(rows, slots, 0)
                [new] = choices(rows, slots, 1)
                cell = b.evaluate(rows, slots, labels)
                values = deltas(base, new, labels)
                start, weights = b.distribution([cell])
                expected = Counter(values)
                self.assertEqual(
                    (start, start + len(weights) - 1), (min(values), max(values))
                )
                for j, count in enumerate(weights):
                    self.assertEqual(
                        Fraction(count, sum(weights)),
                        Fraction(expected[start + j], len(values)),
                    )
                self.assertEqual(cell.averaged, Fraction(sum(values), len(values)))
                fixed = tuple(
                    x[3] for x in sorted(rows, key=lambda r: (-r[1][0], r[2]))[:slots]
                )
                fixed_values = []
                mean_values = []
                for bits in itertools.product((0, 1), repeat=len(missing)):
                    result = labels.copy()
                    for i, y in zip(missing, bits, strict=True):
                        result[i] = y
                    fixed_values.extend(deltas([fixed], new, result))
                    mean_values.append(
                        Fraction(sum(deltas(base, new, result)), len(base))
                    )
                for vals, level, offsets in (
                    (fixed_values, cell.fixed, cell.fixed_extra),
                    (mean_values, cell.averaged, cell.averaged_extra),
                ):
                    self.assertEqual(
                        (min(vals), max(vals)), tuple(level + d for d in offsets)
                    )

    def test_independent_cell_product(self):
        rows = [("X", (0, i), i, i) for i in range(5)]
        truth = [0, 1, 1, 0, 1]
        choices1 = choices(rows, 1, 0)
        choices2 = choices(rows, 2, 0)
        expected = Counter(
            x + y
            for x, y in itertools.product(
                deltas(choices1, [4], truth), deltas(choices2, [3, 4], truth)
            )
        )
        cells = [b.evaluate(rows, k, truth) for k in (1, 2)]
        lo, weights = b.distribution(cells)
        self.assertEqual({lo + i: v for i, v in enumerate(weights)}, expected)
        stats = b.lottery(cells)
        self.assertEqual(
            stats["p_win"], sum(v for k, v in expected.items() if k > 0) / 50
        )

    def test_capacity_conservation_and_largest_remainders(self):
        for sizes in itertools.product(range(1, 5), repeat=3):
            day = [(a,) for a, n in zip("BCA", sizes, strict=True) for _ in range(n)]
            for n in range(len(day) + 1):
                cells = b.allocations(day, n, True)
                self.assertEqual(sum(k for _, k in cells), n)
                self.assertEqual(b.allocations(day, n, False), [(day, n)])
                self.assertTrue(
                    all(
                        abs(k * len(day) - len(rows) * n) < len(day)
                        for rows, k in cells
                    )
                )
                if sizes == (2, 2, 2) and n == 1:
                    self.assertEqual([rows[0][0] for rows, k in cells if k], ["A"])
        with self.assertRaises(ValueError):
            b.allocations([("A",)], 2, True)

    def test_does_not_assume_two_tied_models_are_independent(self):
        rows = [("A", (0, 0), i, i) for i in range(3)]
        with self.assertRaisesRegex(ValueError, "joint permutation"):
            b.evaluate(rows, 2, [0, 1, 1])

    def test_fixed_schedules_can_have_variable_lottery(self):
        rows = [("A", (0, i), i, i) for i in range(2)]
        cell = b.evaluate(rows, 1, [0, 1])
        result = b.summarize([(1, [cell], [cell])] * 7, False)
        self.assertEqual(result["quota"]["averaged"]["ci95_7d"], [50, 50])
        self.assertEqual(result["quota"]["lottery"]["support"], [0, 7])
        self.assertEqual(result["interaction"]["averaged"]["ci95_7d"], [0, 0])
        self.assertNotIn("lottery", result["interaction"])

    def test_variable_dates_without_ties(self):
        rows = [("X", (1 - i, i), i, i) for i in range(2)]
        results = [b.evaluate(rows, 1, truth) for truth in ([0, 1], [1, 0])]
        summary = b.summarize([(1, [c], [c]) for c in results], True)
        self.assertEqual(summary["pooled"]["lottery"]["support"], [0, 0])
        self.assertEqual(summary["pooled"]["averaged"]["ci95_1d"], [-100, 100])

    def test_shared_circular_draws_use_total_slots(self):
        rows = [[1, 1, -1], [6, -3, 3], [2, 0, 0], [2, 1, -1], [3, 0, 0]]
        starts = np.random.default_rng(b.SEED + 2).integers(5, size=(b.DRAWS, 3))
        observed = []
        for draw in starts:
            sampled = [rows[(j + k) % 5] for j in draw for k in (0, 1)][:5]
            observed.append(
                100 * sum(r[1] for r in sampled) / sum(r[0] for r in sampled)
            )
        lo, hi = np.percentile(observed, [2.5, 97.5])
        np.testing.assert_allclose(b.intervals(rows, 2), [[lo, hi], [-hi, -lo]])

    def test_published_january(self):
        period = json.loads(b.OUTPUT.read_text())["2025-01"]
        self.assertEqual((period["scheduled"], period["slots"]), (19131, 1897))
        quota = period["quota"]
        self.assertEqual(quota["ties"]["tied_slots"], 1471)
        self.assertEqual(quota["fixed"]["delta"], 32)
        self.assertEqual(quota["averaged"]["delta"], 23.502259)
        self.assertEqual(quota["lottery"]["q025"], 5)
        self.assertEqual(quota["lottery"]["q975"], 43)
        self.assertLess(quota["averaged"]["ci95_7d"][0], 0)
        self.assertGreater(quota["fixed"]["ci95_7d"][0], 0)


if __name__ == "__main__":
    unittest.main()

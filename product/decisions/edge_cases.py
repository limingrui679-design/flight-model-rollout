import gzip
import importlib.util
import unittest
from fractions import Fraction
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "replay", Path(__file__).with_name("check.py")
)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class TestLaunch(unittest.TestCase):
    def test_ties_and_feasibility(self):
        table = [
            ((), 0, Fraction(0), True),
            ((4,), 10, Fraction(1, 7), True),
            ((0,), 10, Fraction(1, 7), True),
            ((3, 4), 10, Fraction(1, 7), True),
            ((5,), 8, Fraction(1, 6), False),
        ]
        self.assertEqual(mod.choose(table, 0, "hits")[0], ())
        self.assertEqual(mod.choose(table, 2, "hits")[0], (0,))
        self.assertEqual(mod.choose(table, 2, "network")[0], (5,))
        self.assertEqual(mod.choose(table, 2, "each")[0], (0,))
        with self.assertRaises(ValueError):
            mod.choose(table, 10, "hits")
        with self.assertRaises(ValueError):
            mod.choose(table, 1, "test_period")

    def test_cross_airport_offset(self):
        # Gains alternate. Either airport can lose 1 alone, together they always gain 2.
        def panel(a, b):
            return [[10, 2, x, 0, 0, 30] for x in [a, b] + [0] * 7]

        options = mod.subset_table([[panel(3, -1)], [panel(-1, 3)]])
        self.assertEqual(
            mod.choose(options, 2, "network"), ((0, 1), 4, Fraction(2, 90), False)
        )
        self.assertEqual(mod.choose(options, 2, "each")[0], ())

    def test_bad_or_incomplete_rows(self):
        head = "day,seed,origin,scheduled,slots,shared,base,candidate,base_unknown,candidate_unknown\n"
        line = "2025-04-01,0,ATL,20,2,1,1,2,0,0\n"
        for row, reason in [
            (line, "Incomplete"),
            (line + line, "Invalid origin"),
            (line.replace("2,0,0", "2,0,1"), "Invalid paired"),
            (line.replace("04-01", "09-01"), "Invalid origin"),
        ]:
            with self.assertRaisesRegex(ValueError, reason):
                mod.blocks(gzip.compress((head + row).encode()))


if __name__ == "__main__":
    unittest.main()

"""citizens.py: largest-remainder figures, median age and the age row (DANE projections by single year of age)."""

import unittest

from pipeline.build import citizens as C


class LargestRemainderTest(unittest.TestCase):
    def test_sums_exactly(self):
        out = C.largest_remainder({"a": 1, "b": 1, "c": 1}, 10)
        self.assertEqual(sum(out.values()), 10)
        self.assertEqual(sorted(out.values()), [3, 3, 4])

    def test_zero_and_negative(self):
        self.assertEqual(C.largest_remainder({"a": 0, "b": 0}, 4), {"a": 0, "b": 0})
        self.assertEqual(C.largest_remainder({"a": -5, "b": 5}, 4), {"a": 0, "b": 4})


class AgeRowTest(unittest.TestCase):
    def test_groups_and_median(self):
        ages = [10] * 101  # 10 people at every age 0..100
        row = C.age_row(ages)
        self.assertEqual(row["total"], 1010)
        self.assertEqual(row["counts"], {"child": 180, "young": 170, "midlife": 300, "elder": 360})
        self.assertEqual(sum(row["figures"].values()), C.FIGURES)
        self.assertAlmostEqual(row["median"], 50.5, places=1)

    def test_empty_is_null_not_zero(self):
        self.assertIsNone(C.age_row([0] * 101))
        self.assertIsNone(C.median_age([]))


if __name__ == "__main__":
    unittest.main()

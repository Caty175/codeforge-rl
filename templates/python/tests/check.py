import unittest

from challenge import distinct


class DistinctTests(unittest.TestCase):
    def test_distinct(self):
        for values, expected in [([], 0), ([1, 2, 1], 2), ([-1, -1], 1), ([3, 2, 1], 3)]:
            original = values.copy()
            self.assertEqual(distinct(values), expected)
            self.assertEqual(values, original)


if __name__ == "__main__":
    unittest.main()

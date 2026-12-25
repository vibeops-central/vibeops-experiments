import unittest

import stats


class MedianTests(unittest.TestCase):
    def test_odd_length_unsorted(self):
        self.assertEqual(stats.median([3, 1, 2]), 2)

    def test_even_length_averages_middle_pair(self):
        self.assertEqual(stats.median([4, 1, 3, 2]), 2.5)

    def test_single_value(self):
        self.assertEqual(stats.median([5]), 5)

    def test_empty_raises_value_error(self):
        with self.assertRaises(ValueError):
            stats.median([])


if __name__ == "__main__":
    unittest.main()

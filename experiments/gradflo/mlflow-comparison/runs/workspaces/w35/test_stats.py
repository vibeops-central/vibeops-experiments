import unittest

from stats import median


class MedianTests(unittest.TestCase):
    def test_odd_length(self):
        self.assertEqual(median([3, 1, 2]), 2)

    def test_even_length_averages_middle_pair(self):
        self.assertEqual(median([1, 2, 3, 4]), 2.5)
        self.assertEqual(median([4, 1]), 2.5)

    def test_unsorted_input(self):
        self.assertEqual(median([9, 1, 5, 7, 3]), 5)

    def test_single_value(self):
        self.assertEqual(median([42]), 42)

    def test_duplicates(self):
        self.assertEqual(median([2, 2, 2, 2]), 2)
        self.assertEqual(median([1, 1, 5, 5]), 3)

    def test_negative_and_float(self):
        self.assertEqual(median([-3, -1, 2.5]), -1)

    def test_input_not_mutated(self):
        data = [3, 1, 2]
        median(data)
        self.assertEqual(data, [3, 1, 2])

    def test_tuple_input(self):
        self.assertEqual(median((5, 1, 3)), 3)

    def test_empty_raises(self):
        with self.assertRaises(ValueError):
            median([])

    def test_non_numeric_raises(self):
        with self.assertRaises(ValueError):
            median([1, "2", 3])

    def test_bool_raises(self):
        with self.assertRaises(ValueError):
            median([1, True, 3])

    def test_nan_raises(self):
        with self.assertRaises(ValueError):
            median([1, float("nan"), 3])

    def test_non_iterable_raises(self):
        with self.assertRaises(ValueError):
            median(5)


if __name__ == "__main__":
    unittest.main()

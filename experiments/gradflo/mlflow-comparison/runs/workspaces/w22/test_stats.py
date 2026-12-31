import unittest

from stats import median


class MedianTests(unittest.TestCase):
    def test_empty_raises_value_error(self):
        with self.assertRaises(ValueError):
            median([])

    def test_empty_iterable_raises_value_error(self):
        with self.assertRaises(ValueError):
            median(iter([]))

    def test_single_value(self):
        self.assertEqual(median([7]), 7)

    def test_odd_length_unsorted(self):
        self.assertEqual(median([5, 1, 3]), 3)

    def test_even_length_averages_middle_pair(self):
        self.assertEqual(median([1, 2, 3, 4]), 2.5)

    def test_even_length_unsorted(self):
        self.assertEqual(median([4, 1, 3, 2]), 2.5)

    def test_repeated_values(self):
        self.assertEqual(median([2, 2, 2, 2]), 2)
        self.assertEqual(median([1, 2, 2, 2, 9]), 2)

    def test_negative_and_float_values(self):
        self.assertEqual(median([-3.5, -1, 2.25]), -1)

    def test_input_not_mutated(self):
        data = [3, 1, 2]
        median(data)
        self.assertEqual(data, [3, 1, 2])

    def test_tuple_input(self):
        self.assertEqual(median((10, 20)), 15)

    def test_non_numeric_raises_value_error(self):
        with self.assertRaises(ValueError):
            median([1, "2", 3])

    def test_bool_raises_value_error(self):
        with self.assertRaises(ValueError):
            median([True, 2, 3])

    def test_nan_raises_value_error(self):
        with self.assertRaises(ValueError):
            median([1.0, float("nan"), 3.0])


if __name__ == "__main__":
    unittest.main()

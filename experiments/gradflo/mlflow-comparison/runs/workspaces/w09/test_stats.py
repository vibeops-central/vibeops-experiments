"""Tests for stats.median edge cases."""

import unittest

import stats


class MedianTests(unittest.TestCase):
    def test_odd_length_unsorted(self):
        self.assertEqual(stats.median([3, 1, 2]), 2)

    def test_even_length_averages_middle_pair(self):
        self.assertEqual(stats.median([1, 2, 3, 4]), 2.5)
        self.assertEqual(stats.median([4, 1, 3, 2]), 2.5)

    def test_single_element(self):
        self.assertEqual(stats.median([7]), 7)

    def test_two_elements(self):
        self.assertEqual(stats.median([10, 0]), 5)

    def test_repeated_values(self):
        self.assertEqual(stats.median([5, 5, 5]), 5)
        self.assertEqual(stats.median([1, 5, 5, 5, 9]), 5)
        self.assertEqual(stats.median([2, 2, 4, 4]), 3)

    def test_negative_and_float_values(self):
        self.assertEqual(stats.median([-3, -1, -2]), -2)
        self.assertEqual(stats.median([0.5, 1.5]), 1.0)

    def test_input_not_mutated(self):
        data = [3, 1, 2]
        stats.median(data)
        self.assertEqual(data, [3, 1, 2])

    def test_accepts_tuple_and_generator(self):
        self.assertEqual(stats.median((9, 1, 5)), 5)
        self.assertEqual(stats.median(x for x in [4, 2]), 3)

    def test_empty_list_raises_value_error(self):
        with self.assertRaises(ValueError):
            stats.median([])

    def test_empty_generator_raises_value_error(self):
        with self.assertRaises(ValueError):
            stats.median(x for x in [])

    def test_non_numeric_item_raises_value_error(self):
        with self.assertRaises(ValueError):
            stats.median([1, "2", 3])

    def test_none_item_raises_value_error(self):
        with self.assertRaises(ValueError):
            stats.median([1, None])

    def test_bool_item_raises_value_error(self):
        with self.assertRaises(ValueError):
            stats.median([True, 2, 3])

    def test_nan_raises_value_error(self):
        with self.assertRaises(ValueError):
            stats.median([1.0, float("nan"), 3.0])

    def test_non_iterable_raises_value_error(self):
        with self.assertRaises(ValueError):
            stats.median(5)


if __name__ == "__main__":
    unittest.main()

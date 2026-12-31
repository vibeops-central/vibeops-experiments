import unittest

from stats import mean, median


class MedianTests(unittest.TestCase):
    def test_odd_length_sorted(self):
        self.assertEqual(median([1, 2, 3]), 2)

    def test_odd_length_unsorted(self):
        self.assertEqual(median([3, 1, 2]), 2)

    def test_odd_length_reverse_sorted(self):
        self.assertEqual(median([5, 4, 3, 2, 1]), 3)

    def test_even_length_averages_middle_two(self):
        self.assertEqual(median([1, 2, 3, 4]), 2.5)

    def test_even_length_unsorted_averages_middle_two(self):
        self.assertEqual(median([4, 1, 3, 2]), 2.5)

    def test_even_length_with_large_outlier(self):
        self.assertEqual(median([1, 3, 2, 10]), 2.5)

    def test_single_value(self):
        self.assertEqual(median([7]), 7)

    def test_two_values(self):
        self.assertEqual(median([10, 4]), 7)

    def test_duplicates(self):
        self.assertEqual(median([2, 2, 2, 9]), 2)

    def test_negative_numbers(self):
        self.assertEqual(median([-5, -1, -3]), -3)

    def test_floats(self):
        self.assertAlmostEqual(median([0.5, 1.5, 0.25, 2.0]), 1.0)

    def test_does_not_mutate_input(self):
        values = [3, 1, 2]
        median(values)
        self.assertEqual(values, [3, 1, 2])

    def test_empty_list_raises_value_error(self):
        with self.assertRaises(ValueError):
            median([])


class MeanTests(unittest.TestCase):
    def test_mean_unchanged(self):
        self.assertEqual(mean([1, 2, 3, 4]), 2.5)


if __name__ == "__main__":
    unittest.main()

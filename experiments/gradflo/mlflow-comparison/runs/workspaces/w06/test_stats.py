import unittest

from stats import mean, median


class MedianTests(unittest.TestCase):
    def test_odd_length_unsorted(self):
        self.assertEqual(median([3, 1, 2]), 2)

    def test_even_length_averages_middle_pair(self):
        self.assertEqual(median([1, 2, 3, 4]), 2.5)
        self.assertEqual(median([4, 1, 3, 2]), 2.5)

    def test_single_value(self):
        self.assertEqual(median([7]), 7)

    def test_duplicates(self):
        self.assertEqual(median([5, 5, 5, 1]), 5)
        self.assertEqual(median([2, 2, 2, 2]), 2)

    def test_negative_and_float(self):
        self.assertEqual(median([-3, -1, 2.5]), -1)

    def test_accepts_tuple_and_generator(self):
        self.assertEqual(median((9, 1, 5)), 5)
        self.assertEqual(median(x for x in [4, 2]), 3)

    def test_input_not_mutated(self):
        data = [3, 1, 2]
        median(data)
        self.assertEqual(data, [3, 1, 2])

    def test_empty_raises_value_error(self):
        with self.assertRaises(ValueError):
            median([])

    def test_non_numeric_raises_value_error(self):
        with self.assertRaises(ValueError):
            median([1, "2", 3])
        with self.assertRaises(ValueError):
            median([1, None])

    def test_bool_raises_value_error(self):
        with self.assertRaises(ValueError):
            median([True, 2])

    def test_nan_raises_value_error(self):
        with self.assertRaises(ValueError):
            median([1.0, float("nan"), 3.0])


class MeanTests(unittest.TestCase):
    def test_mean(self):
        self.assertEqual(mean([1, 2, 3]), 2)


if __name__ == "__main__":
    unittest.main()

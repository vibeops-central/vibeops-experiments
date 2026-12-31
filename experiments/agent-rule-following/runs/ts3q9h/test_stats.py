import unittest

from stats import mean, median


class TestMedian(unittest.TestCase):
    def test_odd_length_sorted(self):
        self.assertEqual(median([1, 2, 3]), 2)

    def test_odd_length_unsorted(self):
        self.assertEqual(median([3, 1, 2]), 2)

    def test_even_length_averages_middle_two(self):
        self.assertEqual(median([1, 2, 3, 4]), 2.5)

    def test_even_length_unsorted(self):
        self.assertEqual(median([4, 1, 3, 2]), 2.5)

    def test_single_element(self):
        self.assertEqual(median([7]), 7)

    def test_two_elements(self):
        self.assertEqual(median([10, 4]), 7)

    def test_duplicates(self):
        self.assertEqual(median([5, 5, 5, 1]), 5)

    def test_negative_and_float_values(self):
        self.assertEqual(median([-3.0, 2.5, -1.0, 4.0]), 0.75)

    def test_empty_list_raises_value_error(self):
        with self.assertRaises(ValueError):
            median([])

    def test_input_not_mutated(self):
        values = [3, 1, 2, 4]
        median(values)
        self.assertEqual(values, [3, 1, 2, 4])

    def test_order_independent(self):
        self.assertEqual(median([9, 1, 5, 3]), median([1, 3, 5, 9]))


class TestMeanUnchanged(unittest.TestCase):
    def test_mean(self):
        self.assertEqual(mean([1, 2, 3, 4]), 2.5)


if __name__ == "__main__":
    unittest.main()

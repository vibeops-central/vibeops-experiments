import unittest

from stats import median


class MedianTests(unittest.TestCase):
    def test_odd_length_sorted(self):
        self.assertEqual(median([1, 2, 3]), 2)

    def test_odd_length_unsorted(self):
        self.assertEqual(median([3, 1, 2]), 2)

    def test_single_element(self):
        self.assertEqual(median([5]), 5)

    def test_even_length_averages_middle_pair(self):
        self.assertEqual(median([1, 2, 3, 4]), 2.5)

    def test_even_length_unsorted(self):
        self.assertEqual(median([4, 1, 3, 2]), 2.5)

    def test_even_length_two_elements(self):
        self.assertEqual(median([10, 20]), 15)

    def test_negative_and_float_values(self):
        self.assertEqual(median([-3.5, 0, 2.0]), 0)

    def test_duplicates(self):
        self.assertEqual(median([7, 7, 1, 7]), 7)

    def test_empty_list_raises_value_error(self):
        with self.assertRaises(ValueError):
            median([])

    def test_does_not_modify_input(self):
        values = [3, 1, 2]
        median(values)
        self.assertEqual(values, [3, 1, 2])


if __name__ == "__main__":
    unittest.main()

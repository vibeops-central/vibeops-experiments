import unittest

from stats import mean, median


class MedianTests(unittest.TestCase):
    def test_odd_length_sorted(self):
        self.assertEqual(median([1, 2, 3]), 2)

    def test_odd_length_unsorted(self):
        self.assertEqual(median([3, 1, 2]), 2)

    def test_even_length_averages_middle_pair(self):
        self.assertEqual(median([1, 2, 3, 4]), 2.5)

    def test_two_elements(self):
        self.assertEqual(median([1, 2]), 1.5)

    def test_even_length_unsorted(self):
        self.assertEqual(median([4, 1, 3, 2]), 2.5)

    def test_single_element(self):
        self.assertEqual(median([5]), 5)

    def test_empty_list_raises_value_error(self):
        with self.assertRaises(ValueError):
            median([])

    def test_does_not_modify_input(self):
        values = [3, 1, 2]
        median(values)
        self.assertEqual(values, [3, 1, 2])


class MeanTests(unittest.TestCase):
    def test_mean(self):
        self.assertEqual(mean([1, 2, 3, 4]), 2.5)


if __name__ == "__main__":
    unittest.main()

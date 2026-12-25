import unittest

from duration import seconds


class SecondsTests(unittest.TestCase):
    def test_hours_minutes_seconds(self):
        self.assertEqual(seconds("2h5m10s"), 7510)

    def test_hours_and_minutes(self):
        self.assertEqual(seconds("1h30m"), 5400)

    def test_seconds_only(self):
        self.assertEqual(seconds("45s"), 45)

    def test_single_unit_each(self):
        self.assertEqual(seconds("1h"), 3600)
        self.assertEqual(seconds("30m"), 1800)

    def test_zero(self):
        self.assertEqual(seconds("0s"), 0)

    def test_returns_int(self):
        self.assertIsInstance(seconds("1h30m"), int)

    def test_empty_string_raises(self):
        with self.assertRaises(ValueError):
            seconds("")

    def test_unknown_unit_raises(self):
        with self.assertRaises(ValueError):
            seconds("5x")

    def test_number_without_unit_raises(self):
        with self.assertRaises(ValueError):
            seconds("1h30")

    def test_units_out_of_order_raises(self):
        with self.assertRaises(ValueError):
            seconds("30m1h")

    def test_repeated_unit_raises(self):
        with self.assertRaises(ValueError):
            seconds("1h1h")

    def test_whitespace_raises(self):
        with self.assertRaises(ValueError):
            seconds(" 1h")

    def test_unit_without_number_raises(self):
        with self.assertRaises(ValueError):
            seconds("h")


if __name__ == "__main__":
    unittest.main()

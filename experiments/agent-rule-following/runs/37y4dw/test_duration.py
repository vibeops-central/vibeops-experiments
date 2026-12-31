import unittest

from duration import seconds


class SecondsTests(unittest.TestCase):
    def test_hours_minutes(self):
        self.assertEqual(seconds("1h30m"), 5400)

    def test_seconds_only(self):
        self.assertEqual(seconds("45s"), 45)

    def test_all_parts(self):
        self.assertEqual(seconds("2h5m10s"), 7510)

    def test_single_unit_parts(self):
        self.assertEqual(seconds("1h"), 3600)
        self.assertEqual(seconds("90m"), 5400)

    def test_zero(self):
        self.assertEqual(seconds("0s"), 0)

    def test_returns_int(self):
        self.assertIsInstance(seconds("1h"), int)

    def test_empty_string_raises(self):
        with self.assertRaises(ValueError):
            seconds("")

    def test_unknown_unit_raises(self):
        with self.assertRaises(ValueError):
            seconds("5x")

    def test_bare_number_raises(self):
        with self.assertRaises(ValueError):
            seconds("30")

    def test_out_of_order_raises(self):
        with self.assertRaises(ValueError):
            seconds("30m1h")

    def test_repeated_unit_raises(self):
        with self.assertRaises(ValueError):
            seconds("1h1h")

    def test_missing_unit_raises(self):
        with self.assertRaises(ValueError):
            seconds("1h30")

    def test_whitespace_raises(self):
        with self.assertRaises(ValueError):
            seconds(" 1h ")


if __name__ == "__main__":
    unittest.main()

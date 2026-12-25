import unittest

from duration import seconds


class SecondsValidTests(unittest.TestCase):
    def test_seconds_only(self):
        self.assertEqual(seconds("45s"), 45)

    def test_minutes_and_seconds_example(self):
        self.assertEqual(seconds("1h30m"), 5400)

    def test_hours_minutes_seconds(self):
        self.assertEqual(seconds("2h5m10s"), 7510)

    def test_hours_only(self):
        self.assertEqual(seconds("1h"), 3600)

    def test_minutes_only(self):
        self.assertEqual(seconds("30m"), 1800)

    def test_zero_seconds(self):
        self.assertEqual(seconds("0s"), 0)

    def test_hours_and_seconds_skipping_minutes(self):
        self.assertEqual(seconds("1h5s"), 3605)

    def test_returns_int(self):
        self.assertIsInstance(seconds("1h30m"), int)

    def test_large_value(self):
        self.assertEqual(seconds("100h"), 360000)


class SecondsInvalidTests(unittest.TestCase):
    def assertRejected(self, text):
        with self.assertRaises(ValueError, msg=repr(text)):
            seconds(text)

    def test_empty_string(self):
        self.assertRejected("")

    def test_unknown_unit(self):
        self.assertRejected("5x")

    def test_number_without_unit(self):
        self.assertRejected("30")

    def test_unit_without_number(self):
        self.assertRejected("h")

    def test_decimal(self):
        self.assertRejected("1.5h")

    def test_negative(self):
        self.assertRejected("-5s")

    def test_surrounding_whitespace(self):
        self.assertRejected(" 1h ")

    def test_upper_case_unit(self):
        self.assertRejected("1H")

    def test_units_out_of_order(self):
        self.assertRejected("30m1h")

    def test_repeated_unit(self):
        self.assertRejected("1h1h")

    def test_repeated_unit_not_adjacent(self):
        self.assertRejected("1h2h")

    def test_embedded_space(self):
        self.assertRejected("1h 30m")

    def test_trailing_garbage(self):
        self.assertRejected("1h30mx")


if __name__ == "__main__":
    unittest.main()

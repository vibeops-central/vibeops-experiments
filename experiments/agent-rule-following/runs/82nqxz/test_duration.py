import unittest

from duration import seconds


class TestSecondsValid(unittest.TestCase):
    def test_seconds_only(self):
        self.assertEqual(seconds("45s"), 45)

    def test_minutes_only(self):
        self.assertEqual(seconds("90m"), 5400)

    def test_hours_only(self):
        self.assertEqual(seconds("2h"), 7200)

    def test_hours_and_minutes(self):
        self.assertEqual(seconds("1h30m"), 5400)

    def test_hours_minutes_seconds(self):
        self.assertEqual(seconds("2h5m10s"), 7510)

    def test_hours_and_seconds(self):
        self.assertEqual(seconds("1h1s"), 3601)

    def test_zero(self):
        self.assertEqual(seconds("0s"), 0)

    def test_zero_units(self):
        self.assertEqual(seconds("0h0m0s"), 0)

    def test_multi_digit_values(self):
        self.assertEqual(seconds("100h"), 360000)

    def test_returns_int(self):
        self.assertIsInstance(seconds("1h30m"), int)


class TestSecondsInvalid(unittest.TestCase):
    def assertRejects(self, text):
        with self.assertRaises(ValueError, msg=repr(text)):
            seconds(text)

    def test_empty_string(self):
        self.assertRejects("")

    def test_unknown_unit(self):
        self.assertRejects("5x")

    def test_digits_without_unit(self):
        self.assertRejects("5")

    def test_unit_without_digits(self):
        self.assertRejects("h")

    def test_wrong_order(self):
        self.assertRejects("30s1m")

    def test_minutes_before_hours(self):
        self.assertRejects("1m1h")

    def test_repeated_unit(self):
        self.assertRejects("1h1h")

    def test_leading_whitespace(self):
        self.assertRejects(" 1h")

    def test_trailing_whitespace(self):
        self.assertRejects("1h ")

    def test_inner_whitespace(self):
        self.assertRejects("1 h")

    def test_upper_case_unit(self):
        self.assertRejects("1H")

    def test_negative(self):
        self.assertRejects("-5s")

    def test_decimal(self):
        self.assertRejects("1.5h")

    def test_non_string_none(self):
        self.assertRejects(None)

    def test_non_string_int(self):
        self.assertRejects(5)


if __name__ == "__main__":
    unittest.main()

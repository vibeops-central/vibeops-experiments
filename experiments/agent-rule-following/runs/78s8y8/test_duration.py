import unittest

from duration import seconds


class SecondsValidTests(unittest.TestCase):
    def test_seconds_only(self):
        self.assertEqual(seconds("45s"), 45)

    def test_minutes_and_seconds(self):
        self.assertEqual(seconds("1m30s"), 90)

    def test_hours_and_minutes(self):
        self.assertEqual(seconds("1h30m"), 5400)

    def test_hours_minutes_seconds(self):
        self.assertEqual(seconds("2h5m10s"), 7510)

    def test_single_hour(self):
        self.assertEqual(seconds("1h"), 3600)

    def test_single_minute(self):
        self.assertEqual(seconds("10m"), 600)

    def test_zero_seconds(self):
        self.assertEqual(seconds("0s"), 0)

    def test_multi_digit_count(self):
        self.assertEqual(seconds("90m"), 5400)

    def test_returns_int(self):
        self.assertIsInstance(seconds("1h30m"), int)


class SecondsInvalidTests(unittest.TestCase):
    def assertInvalid(self, text):
        with self.assertRaises(ValueError, msg=repr(text)):
            seconds(text)

    def test_empty_string(self):
        self.assertInvalid("")

    def test_unknown_unit(self):
        self.assertInvalid("5x")

    def test_wrong_order(self):
        self.assertInvalid("30m1h")

    def test_seconds_before_minutes(self):
        self.assertInvalid("10s5m")

    def test_repeated_unit(self):
        self.assertInvalid("1h1h")

    def test_unit_without_count(self):
        self.assertInvalid("h")

    def test_count_without_unit(self):
        self.assertInvalid("5")

    def test_unit_before_count(self):
        self.assertInvalid("m5")

    def test_fractional_count(self):
        self.assertInvalid("1.5h")

    def test_negative_count(self):
        self.assertInvalid("-5s")

    def test_explicit_plus_sign(self):
        self.assertInvalid("+5s")

    def test_leading_whitespace(self):
        self.assertInvalid(" 1h")

    def test_trailing_whitespace(self):
        self.assertInvalid("1h ")

    def test_space_between_groups(self):
        self.assertInvalid("1h 30m")

    def test_upper_case_unit(self):
        self.assertInvalid("1H")

    def test_non_ascii_digits(self):
        self.assertInvalid("\u0661h")

    def test_plain_words(self):
        self.assertInvalid("soon")


if __name__ == "__main__":
    unittest.main()

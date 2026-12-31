import unittest

from duration import seconds


class SecondsValidTests(unittest.TestCase):
    def test_hours_minutes_seconds(self):
        self.assertEqual(seconds("2h5m10s"), 7510)

    def test_hours_and_minutes(self):
        self.assertEqual(seconds("1h30m"), 5400)

    def test_seconds_only(self):
        self.assertEqual(seconds("45s"), 45)

    def test_minutes_only(self):
        self.assertEqual(seconds("3m"), 180)

    def test_hours_only(self):
        self.assertEqual(seconds("10h"), 36000)

    def test_zero_values(self):
        self.assertEqual(seconds("0s"), 0)
        self.assertEqual(seconds("0h0m0s"), 0)

    def test_multi_digit_values_and_returns_int(self):
        result = seconds("120m")
        self.assertEqual(result, 7200)
        self.assertIsInstance(result, int)

    def test_skipped_units(self):
        self.assertEqual(seconds("1h10s"), 3610)


class SecondsInvalidTests(unittest.TestCase):
    def assertInvalid(self, value):
        with self.assertRaises(ValueError):
            seconds(value)

    def test_empty_string(self):
        self.assertInvalid("")

    def test_unit_without_number(self):
        self.assertInvalid("h")
        self.assertInvalid("ms")

    def test_number_without_unit(self):
        self.assertInvalid("5")

    def test_unknown_unit(self):
        self.assertInvalid("5x")
        self.assertInvalid("5d")

    def test_wrong_order(self):
        self.assertInvalid("30m1h")
        self.assertInvalid("10s5m")

    def test_repeated_units(self):
        self.assertInvalid("1h1h")
        self.assertInvalid("1m2m")
        self.assertInvalid("1s2s")

    def test_repeated_separators(self):
        self.assertInvalid("1h30m,")
        self.assertInvalid("1h,30m")
        self.assertInvalid("1h--30m")

    def test_whitespace(self):
        self.assertInvalid(" 1h")
        self.assertInvalid("1h ")
        self.assertInvalid("1h 30m")
        self.assertInvalid("1h\n")

    def test_uppercase_units(self):
        self.assertInvalid("1H")
        self.assertInvalid("5M")

    def test_negative_and_signed(self):
        self.assertInvalid("-5s")
        self.assertInvalid("+5s")

    def test_fractional_values(self):
        self.assertInvalid("1.5h")

    def test_non_ascii_digits(self):
        self.assertInvalid("\u0665s")

    def test_non_string_input(self):
        self.assertInvalid(None)
        self.assertInvalid(45)
        self.assertInvalid(["1h"])


if __name__ == "__main__":
    unittest.main()

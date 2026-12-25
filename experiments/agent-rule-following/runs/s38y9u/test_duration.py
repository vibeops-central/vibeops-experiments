import unittest

from duration import seconds


class SecondsValidTests(unittest.TestCase):
    def test_seconds_only(self):
        self.assertEqual(seconds("45s"), 45)

    def test_zero_seconds(self):
        self.assertEqual(seconds("0s"), 0)

    def test_hours_and_minutes(self):
        self.assertEqual(seconds("1h30m"), 5400)

    def test_hours_minutes_and_seconds(self):
        self.assertEqual(seconds("2h5m10s"), 7510)

    def test_hours_only(self):
        self.assertEqual(seconds("3h"), 10800)

    def test_minutes_only(self):
        self.assertEqual(seconds("90m"), 5400)

    def test_hours_and_seconds_without_minutes(self):
        self.assertEqual(seconds("1h5s"), 3605)

    def test_minutes_and_seconds(self):
        self.assertEqual(seconds("10m30s"), 630)

    def test_multi_digit_values(self):
        self.assertEqual(seconds("100h100m100s"), 100 * 3600 + 100 * 60 + 100)

    def test_returns_int(self):
        self.assertIsInstance(seconds("1h30m"), int)


class SecondsInvalidTests(unittest.TestCase):
    def assertRaisesValueError(self, text):
        with self.assertRaises(ValueError, msg=repr(text)):
            seconds(text)

    def test_empty_string(self):
        self.assertRaisesValueError("")

    def test_unknown_unit(self):
        self.assertRaisesValueError("5x")

    def test_number_without_unit(self):
        self.assertRaisesValueError("30")

    def test_unit_without_number(self):
        self.assertRaisesValueError("h")

    def test_trailing_number_without_unit(self):
        self.assertRaisesValueError("1h2")

    def test_out_of_order_units(self):
        self.assertRaisesValueError("30m1h")

    def test_repeated_unit(self):
        self.assertRaisesValueError("1h1h")

    def test_negative_value(self):
        self.assertRaisesValueError("-5s")

    def test_decimal_value(self):
        self.assertRaisesValueError("1.5h")

    def test_leading_space(self):
        self.assertRaisesValueError(" 1h")

    def test_space_between_components(self):
        self.assertRaisesValueError("1h 30m")

    def test_uppercase_unit(self):
        self.assertRaisesValueError("1H")

    def test_plain_word(self):
        self.assertRaisesValueError("abc")


if __name__ == "__main__":
    unittest.main()

import unittest

from duration import seconds


class ValidInputTests(unittest.TestCase):
    def test_seconds_only(self):
        self.assertEqual(seconds("45s"), 45)

    def test_minutes_and_seconds_only_units(self):
        self.assertEqual(seconds("90m"), 5400)
        self.assertEqual(seconds("2h"), 7200)

    def test_hours_and_minutes(self):
        self.assertEqual(seconds("1h30m"), 5400)

    def test_hours_minutes_seconds(self):
        self.assertEqual(seconds("2h5m10s"), 7510)

    def test_hours_and_seconds_without_minutes(self):
        self.assertEqual(seconds("1h1s"), 3601)

    def test_zero_values(self):
        self.assertEqual(seconds("0s"), 0)
        self.assertEqual(seconds("0h0m0s"), 0)

    def test_multi_digit_values(self):
        self.assertEqual(seconds("100h59m59s"), 100 * 3600 + 59 * 60 + 59)

    def test_returns_int(self):
        self.assertIsInstance(seconds("1h30m"), int)


class InvalidInputTests(unittest.TestCase):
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
        self.assertRejected("ms")

    def test_units_out_of_order(self):
        self.assertRejected("30m1h")
        self.assertRejected("10s5m")

    def test_repeated_unit(self):
        self.assertRejected("1h2h")

    def test_whitespace(self):
        self.assertRejected(" 1h")
        self.assertRejected("1h ")
        self.assertRejected("1h 30m")

    def test_trailing_newline(self):
        self.assertRejected("1h\n")

    def test_sign(self):
        self.assertRejected("-5s")
        self.assertRejected("+5s")

    def test_uppercase_unit(self):
        self.assertRejected("1H")

    def test_non_ascii_digits(self):
        self.assertRejected("\u0661s")


class TypeTests(unittest.TestCase):
    def test_non_string_raises_type_error(self):
        with self.assertRaises(TypeError):
            seconds(45)
        with self.assertRaises(TypeError):
            seconds(None)


if __name__ == "__main__":
    unittest.main()

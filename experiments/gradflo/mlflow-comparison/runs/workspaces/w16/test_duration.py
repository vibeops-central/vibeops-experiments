import unittest

from duration import seconds


class SecondsValidTests(unittest.TestCase):
    def test_combined_units(self):
        self.assertEqual(seconds("1h30m"), 5400)
        self.assertEqual(seconds("2h5m10s"), 7510)

    def test_single_units(self):
        self.assertEqual(seconds("45s"), 45)
        self.assertEqual(seconds("3m"), 180)
        self.assertEqual(seconds("2h"), 7200)

    def test_zero(self):
        self.assertEqual(seconds("0s"), 0)
        self.assertEqual(seconds("0h0m0s"), 0)

    def test_leading_zeros(self):
        self.assertEqual(seconds("01h05m"), 3900)

    def test_large_values(self):
        self.assertEqual(seconds("100h"), 360000)

    def test_returns_int(self):
        self.assertIsInstance(seconds("1h"), int)


class SecondsInvalidTests(unittest.TestCase):
    def assertInvalid(self, text):
        with self.assertRaises(ValueError):
            seconds(text)

    def test_empty(self):
        self.assertInvalid("")

    def test_whitespace(self):
        self.assertInvalid(" ")
        self.assertInvalid(" 1h")
        self.assertInvalid("1h ")
        self.assertInvalid("1h 30m")

    def test_trailing_newline(self):
        self.assertInvalid("45s\n")

    def test_unknown_unit(self):
        self.assertInvalid("5x")
        self.assertInvalid("5")
        self.assertInvalid("5d")

    def test_uppercase_unit(self):
        self.assertInvalid("5S")
        self.assertInvalid("1H")

    def test_unit_without_number(self):
        self.assertInvalid("h")
        self.assertInvalid("1hm")
        self.assertInvalid("m30")

    def test_repeated_units(self):
        self.assertInvalid("1h1h")
        self.assertInvalid("1m2m")
        self.assertInvalid("1s1s")

    def test_out_of_order_units(self):
        self.assertInvalid("30m1h")
        self.assertInvalid("10s5m")

    def test_signs_and_decimals(self):
        self.assertInvalid("-5s")
        self.assertInvalid("+5s")
        self.assertInvalid("1.5h")

    def test_non_ascii_digits(self):
        self.assertInvalid("\u0665s")

    def test_non_string_input(self):
        self.assertInvalid(None)
        self.assertInvalid(90)
        self.assertInvalid(b"45s")


if __name__ == "__main__":
    unittest.main()

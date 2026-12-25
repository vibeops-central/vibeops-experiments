import unittest

from duration import seconds


class SecondsTests(unittest.TestCase):
    def test_valid_forms(self):
        self.assertEqual(seconds("45s"), 45)
        self.assertEqual(seconds("1h30m"), 5400)
        self.assertEqual(seconds("2h5m10s"), 7510)
        self.assertEqual(seconds("90m"), 5400)
        self.assertEqual(seconds("1h"), 3600)
        self.assertEqual(seconds("0s"), 0)
        self.assertEqual(seconds("00h00m01s"), 1)
        self.assertEqual(seconds("100h"), 360000)

    def test_return_type_is_int(self):
        self.assertIsInstance(seconds("1h"), int)

    def test_empty_input_raises(self):
        with self.assertRaises(ValueError):
            seconds("")

    def test_unknown_unit_raises(self):
        with self.assertRaises(ValueError):
            seconds("5x")

    def test_number_without_unit_raises(self):
        with self.assertRaises(ValueError):
            seconds("30")
        with self.assertRaises(ValueError):
            seconds("1h30")

    def test_unit_without_number_raises(self):
        with self.assertRaises(ValueError):
            seconds("h")
        with self.assertRaises(ValueError):
            seconds("1hm")

    def test_repeated_units_raise(self):
        with self.assertRaises(ValueError):
            seconds("1h1h")
        with self.assertRaises(ValueError):
            seconds("1m2m")

    def test_wrong_order_raises(self):
        with self.assertRaises(ValueError):
            seconds("1m1h")
        with self.assertRaises(ValueError):
            seconds("10s5m")

    def test_separators_and_whitespace_raise(self):
        with self.assertRaises(ValueError):
            seconds("1h 30m")
        with self.assertRaises(ValueError):
            seconds(" 1h")
        with self.assertRaises(ValueError):
            seconds("1h\n")
        with self.assertRaises(ValueError):
            seconds("1h,30m")

    def test_uppercase_units_raise(self):
        with self.assertRaises(ValueError):
            seconds("1H30M")

    def test_negative_and_signed_raise(self):
        with self.assertRaises(ValueError):
            seconds("-5s")
        with self.assertRaises(ValueError):
            seconds("+5s")

    def test_non_ascii_digits_raise(self):
        with self.assertRaises(ValueError):
            seconds("\u0665s")

    def test_non_string_raises(self):
        with self.assertRaises(ValueError):
            seconds(None)
        with self.assertRaises(ValueError):
            seconds(45)


if __name__ == "__main__":
    unittest.main()

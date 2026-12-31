import unittest

from duration import seconds


class SecondsTests(unittest.TestCase):
    def test_valid_forms(self):
        self.assertEqual(seconds("1h30m"), 5400)
        self.assertEqual(seconds("45s"), 45)
        self.assertEqual(seconds("2h5m10s"), 7510)
        self.assertEqual(seconds("1h"), 3600)
        self.assertEqual(seconds("90m"), 5400)
        self.assertEqual(seconds("0s"), 0)
        self.assertEqual(seconds("007s"), 7)
        self.assertEqual(seconds("100h"), 360000)

    def test_returns_int(self):
        self.assertIsInstance(seconds("1h"), int)

    def test_empty_input(self):
        with self.assertRaises(ValueError):
            seconds("")

    def test_unknown_unit(self):
        with self.assertRaises(ValueError):
            seconds("5x")

    def test_unit_without_number(self):
        for text in ("h", "m", "s", "1hm", "h30m"):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    seconds(text)

    def test_repeated_units(self):
        for text in ("1h1h", "1m2m", "1s1s", "1m1h"):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    seconds(text)

    def test_wrong_order(self):
        for text in ("30m1h", "10s5m", "1s1h"):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    seconds(text)

    def test_whitespace_and_separators(self):
        for text in (" 1h", "1h ", "1h 30m", "1h,30m", "1h--30m", "1:30", "\n45s"):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    seconds(text)

    def test_signs_and_decimals(self):
        for text in ("-5s", "+5s", "1.5h", "1.5"):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    seconds(text)

    def test_unicode_digits_rejected(self):
        with self.assertRaises(ValueError):
            seconds("\u0663s")

    def test_uppercase_rejected(self):
        with self.assertRaises(ValueError):
            seconds("1H")

    def test_bare_number_rejected(self):
        with self.assertRaises(ValueError):
            seconds("30")

    def test_non_string_rejected(self):
        for value in (None, 30, b"30s"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    seconds(value)


if __name__ == "__main__":
    unittest.main()

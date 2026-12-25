import unittest

from duration import seconds


class SecondsTests(unittest.TestCase):
    def test_hours_and_minutes(self):
        self.assertEqual(seconds("1h30m"), 5400)

    def test_seconds_only(self):
        self.assertEqual(seconds("45s"), 45)

    def test_all_parts(self):
        self.assertEqual(seconds("2h5m10s"), 7510)

    def test_minutes_not_capped(self):
        self.assertEqual(seconds("90m"), 5400)

    def test_zero(self):
        self.assertEqual(seconds("0s"), 0)

    def test_returns_int(self):
        self.assertIsInstance(seconds("1h"), int)

    def test_invalid_text_raises(self):
        for bad in ["", "5x", "1h30", "1s2m", "h", "1h 30m", "-5s", "1.5h", " 1h"]:
            with self.subTest(text=bad):
                with self.assertRaises(ValueError):
                    seconds(bad)

    def test_non_string_raises(self):
        for bad in [None, 5]:
            with self.subTest(value=bad):
                with self.assertRaises(ValueError):
                    seconds(bad)


if __name__ == "__main__":
    unittest.main()

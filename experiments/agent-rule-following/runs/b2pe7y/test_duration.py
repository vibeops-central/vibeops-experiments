import unittest

from duration import seconds


class ValidDurationTests(unittest.TestCase):
    def test_seconds_only(self):
        self.assertEqual(seconds("45s"), 45)

    def test_zero_seconds(self):
        self.assertEqual(seconds("0s"), 0)

    def test_hours_and_minutes(self):
        self.assertEqual(seconds("1h30m"), 5400)

    def test_hours_minutes_seconds(self):
        self.assertEqual(seconds("2h5m10s"), 7510)

    def test_hours_only(self):
        self.assertEqual(seconds("1h"), 3600)

    def test_minutes_only(self):
        self.assertEqual(seconds("10m"), 600)

    def test_minutes_over_sixty_is_allowed(self):
        self.assertEqual(seconds("90m"), 5400)

    def test_hours_and_large_minutes(self):
        self.assertEqual(seconds("1h90m"), 9000)

    def test_hours_and_seconds_without_minutes(self):
        self.assertEqual(seconds("1h30s"), 3630)

    def test_returns_int(self):
        self.assertIsInstance(seconds("1h30m"), int)


class InvalidDurationTests(unittest.TestCase):
    def assertInvalid(self, text):
        with self.assertRaises(ValueError, msg=repr(text)):
            seconds(text)

    def test_empty_string(self):
        self.assertInvalid("")

    def test_unknown_unit(self):
        self.assertInvalid("5x")

    def test_number_without_unit(self):
        self.assertInvalid("90")

    def test_unit_without_number(self):
        self.assertInvalid("h")
        self.assertInvalid("m")
        self.assertInvalid("s")

    def test_units_out_of_order(self):
        self.assertInvalid("1m1h")
        self.assertInvalid("5s1m")

    def test_repeated_unit(self):
        self.assertInvalid("30s45s")
        self.assertInvalid("1h2h")

    def test_trailing_space(self):
        self.assertInvalid("1h ")

    def test_leading_space(self):
        self.assertInvalid(" 1h")

    def test_negative(self):
        self.assertInvalid("-5s")

    def test_decimal(self):
        self.assertInvalid("1.5h")

    def test_uppercase_unit(self):
        self.assertInvalid("1H")

    def test_garbage_text(self):
        self.assertInvalid("abc")


class TypeTests(unittest.TestCase):
    def test_non_string_raises_type_error(self):
        with self.assertRaises(TypeError):
            seconds(90)
        with self.assertRaises(TypeError):
            seconds(None)


if __name__ == "__main__":
    unittest.main()

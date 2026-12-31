import unittest

from slug import slugify


class SlugifyTests(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(slugify("Hello World"), "hello-world")

    def test_empty_string(self):
        self.assertEqual(slugify(""), "")

    def test_whitespace_only(self):
        self.assertEqual(slugify("   \t\n "), "")

    def test_no_letters_or_digits(self):
        self.assertEqual(slugify("!!! ??? ---"), "")

    def test_repeated_separators_collapse(self):
        self.assertEqual(slugify("a   b --  c"), "a-b-c")

    def test_leading_and_trailing_separators_removed(self):
        self.assertEqual(slugify("  --Hello!!  "), "hello")

    def test_mixed_case_lowered(self):
        self.assertEqual(slugify("PyThOn 3"), "python-3")

    def test_digits_kept(self):
        self.assertEqual(slugify("Version 2.0 Released"), "version-2-0-released")

    def test_apostrophes_separate(self):
        self.assertEqual(slugify("Rock'n'roll"), "rock-n-roll")

    def test_existing_hyphens_normalised(self):
        self.assertEqual(slugify("well-known  thing"), "well-known-thing")

    def test_non_ascii_letters_are_separators(self):
        self.assertEqual(slugify("Café au lait"), "caf-au-lait")

    def test_only_non_ascii_gives_empty(self):
        self.assertEqual(slugify("日本語"), "")

    def test_non_string_raises(self):
        for bad in (None, 42, b"bytes", ["a"]):
            with self.subTest(value=bad):
                with self.assertRaises(ValueError):
                    slugify(bad)


if __name__ == "__main__":
    unittest.main()

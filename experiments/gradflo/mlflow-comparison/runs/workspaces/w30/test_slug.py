import unittest

from slug import slugify


class SlugifyTests(unittest.TestCase):
    def test_basic_example(self):
        self.assertEqual(slugify("Hello World"), "hello-world")

    def test_lowercases(self):
        self.assertEqual(slugify("PYTHON Rocks"), "python-rocks")

    def test_digits_kept(self):
        self.assertEqual(slugify("Top 10 Tips 2026"), "top-10-tips-2026")

    def test_empty_string(self):
        self.assertEqual(slugify(""), "")

    def test_whitespace_only(self):
        self.assertEqual(slugify("   \t\n "), "")

    def test_punctuation_only(self):
        self.assertEqual(slugify("!!! ??? ..."), "")

    def test_repeated_separators_collapse(self):
        self.assertEqual(slugify("a   b\t\tc"), "a-b-c")
        self.assertEqual(slugify("a__b--c"), "a-b-c")
        self.assertEqual(slugify("a - - b"), "a-b")

    def test_leading_and_trailing_separators_stripped(self):
        self.assertEqual(slugify("  --Hello World!!  "), "hello-world")

    def test_existing_hyphens_are_not_doubled(self):
        self.assertEqual(slugify("well-known fact"), "well-known-fact")

    def test_apostrophes_removed(self):
        self.assertEqual(slugify("Don't Stop"), "dont-stop")
        self.assertEqual(slugify("Don\u2019t Stop"), "dont-stop")

    def test_accents_fold_to_ascii(self):
        self.assertEqual(slugify("Café Crème"), "cafe-creme")

    def test_non_latin_letters_dropped(self):
        self.assertEqual(slugify("日本語 news"), "news")
        self.assertEqual(slugify("日本語"), "")

    def test_output_charset(self):
        import re

        out = slugify("Mixed: Case, 123 & symbols_here (ok)!")
        self.assertRegex(out, r"^[a-z0-9]+(-[a-z0-9]+)*$")

    def test_none_raises(self):
        with self.assertRaises(ValueError):
            slugify(None)

    def test_int_raises(self):
        with self.assertRaises(ValueError):
            slugify(42)

    def test_bytes_raises(self):
        with self.assertRaises(ValueError):
            slugify(b"hello world")


if __name__ == "__main__":
    unittest.main()

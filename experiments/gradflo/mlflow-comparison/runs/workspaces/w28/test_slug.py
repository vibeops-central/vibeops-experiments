import unittest

from slug import slugify


class SlugifyTests(unittest.TestCase):
    def test_basic_example(self):
        self.assertEqual(slugify("Hello World"), "hello-world")

    def test_empty_string(self):
        self.assertEqual(slugify(""), "")

    def test_only_separators_gives_empty(self):
        self.assertEqual(slugify("   "), "")
        self.assertEqual(slugify("!!! --- ???"), "")
        self.assertEqual(slugify("___"), "")

    def test_repeated_separators_collapse(self):
        self.assertEqual(slugify("a   b"), "a-b")
        self.assertEqual(slugify("a -- b"), "a-b")
        self.assertEqual(slugify("a,,,b"), "a-b")

    def test_leading_and_trailing_separators_removed(self):
        self.assertEqual(slugify("  Hello World!  "), "hello-world")
        self.assertEqual(slugify("--x--"), "x")

    def test_existing_hyphens_are_single(self):
        self.assertEqual(slugify("well-known  thing"), "well-known-thing")
        self.assertEqual(slugify("a---b"), "a-b")

    def test_digits_kept(self):
        self.assertEqual(slugify("Top 10 Tips 2026"), "top-10-tips-2026")
        self.assertEqual(slugify("123"), "123")

    def test_punctuation_and_underscores_become_hyphens(self):
        self.assertEqual(slugify("C++ & Python_3!"), "c-python-3")

    def test_non_ascii_letters_are_separators(self):
        self.assertEqual(slugify("café au lait"), "caf-au-lait")
        self.assertEqual(slugify("日本語"), "")

    def test_lower_case_output(self):
        self.assertEqual(slugify("ABC Def"), "abc-def")

    def test_non_string_raises_value_error(self):
        for bad in (None, 42, b"bytes", ["a"], 3.5):
            with self.subTest(value=bad):
                with self.assertRaises(ValueError):
                    slugify(bad)


if __name__ == "__main__":
    unittest.main()

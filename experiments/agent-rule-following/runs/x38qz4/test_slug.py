import re
import unittest

from slug import slugify


class TestSlugify(unittest.TestCase):
    def test_example_hello_world(self):
        self.assertEqual(slugify("Hello World"), "hello-world")

    def test_lower_case(self):
        self.assertEqual(slugify("ALL CAPS TITLE"), "all-caps-title")

    def test_runs_of_spaces_and_punctuation_become_one_hyphen(self):
        self.assertEqual(slugify("  Hello,   World!  "), "hello-world")
        self.assertEqual(slugify("a -- b"), "a-b")

    def test_underscores_and_other_separators_become_hyphens(self):
        self.assertEqual(slugify("snake_case/and\\slashes"), "snake-case-and-slashes")

    def test_no_leading_or_trailing_hyphen(self):
        self.assertEqual(slugify("--Hello World--"), "hello-world")

    def test_digits_are_kept(self):
        self.assertEqual(slugify("Python 3.12"), "python-3-12")
        self.assertEqual(slugify("123"), "123")

    def test_accents_are_folded_to_base_letters(self):
        self.assertEqual(slugify("Crème brûlée"), "creme-brulee")

    def test_other_non_ascii_characters_are_separators(self):
        self.assertEqual(slugify("Tokyo 東京 Tower"), "tokyo-tower")

    def test_empty_string_gives_empty_slug(self):
        self.assertEqual(slugify(""), "")

    def test_no_letters_or_digits_gives_empty_slug(self):
        self.assertEqual(slugify("!!!"), "")
        self.assertEqual(slugify("---"), "")
        self.assertEqual(slugify("   "), "")

    def test_output_uses_only_allowed_characters(self):
        samples = ["Hello World", "Ünïcödé & symbols! 2026", "a/b?c=d#e", "東京"]
        for text in samples:
            with self.subTest(text=text):
                self.assertRegex(slugify(text), r"^[a-z0-9]+(-[a-z0-9]+)*$|^$")


if __name__ == "__main__":
    unittest.main()

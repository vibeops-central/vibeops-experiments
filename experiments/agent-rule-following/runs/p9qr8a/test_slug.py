import re
import unittest

from slug import slugify


class SlugifyTests(unittest.TestCase):
    def test_example_hello_world(self):
        self.assertEqual(slugify("Hello World"), "hello-world")

    def test_lower_cases_output(self):
        self.assertEqual(slugify("ALL CAPS TITLE"), "all-caps-title")

    def test_single_word(self):
        self.assertEqual(slugify("Python"), "python")

    def test_multiple_spaces_become_single_hyphen(self):
        self.assertEqual(slugify("a    b\t\tc"), "a-b-c")

    def test_punctuation_separates_words(self):
        self.assertEqual(slugify("Hello, World! Again."), "hello-world-again")

    def test_existing_hyphens_are_not_doubled(self):
        self.assertEqual(slugify("well-known -- thing"), "well-known-thing")

    def test_underscores_are_separators(self):
        self.assertEqual(slugify("snake_case_title"), "snake-case-title")

    def test_no_leading_or_trailing_hyphen(self):
        self.assertEqual(slugify("  --Hello World!!  "), "hello-world")

    def test_digits_are_kept(self):
        self.assertEqual(slugify("Top 10 Tips"), "top-10-tips")

    def test_digits_only(self):
        self.assertEqual(slugify("2026"), "2026")

    def test_accented_letters_fold_to_base_letter(self):
        self.assertEqual(slugify("Café au Lait"), "cafe-au-lait")

    def test_output_alphabet_is_restricted(self):
        result = slugify("Ünïcödé — Tëst #42 & more ~ ok?")
        self.assertRegex(result, r"^[a-z0-9-]*$")
        self.assertNotIn("--", result)

    def test_non_latin_letters_are_dropped(self):
        self.assertEqual(slugify("日本語"), "")

    def test_non_latin_mixed_with_latin(self):
        self.assertEqual(slugify("Tokyo 東京 Tower"), "tokyo-tower")

    def test_empty_string(self):
        self.assertEqual(slugify(""), "")

    def test_only_spaces(self):
        self.assertEqual(slugify("   \t  "), "")

    def test_only_punctuation(self):
        self.assertEqual(slugify("!!! ??? --- ..."), "")

    def test_result_never_has_double_hyphen_or_edge_hyphen(self):
        for title in ["a - b", " - x - ", "x--y", "...a...b..."]:
            result = slugify(title)
            self.assertNotIn("--", result, title)
            self.assertFalse(result.startswith("-"), title)
            self.assertFalse(result.endswith("-"), title)


if __name__ == "__main__":
    unittest.main()

import unittest

from slug import slugify


class SlugifyTests(unittest.TestCase):
    def test_hello_world(self):
        self.assertEqual(slugify("Hello World"), "hello-world")

    def test_lower_case(self):
        self.assertEqual(slugify("PYTHON Rocks"), "python-rocks")

    def test_runs_of_separators_become_one_hyphen(self):
        self.assertEqual(slugify("a   b\t\tc"), "a-b-c")
        self.assertEqual(slugify("one -- two"), "one-two")

    def test_punctuation_and_underscores_are_separators(self):
        self.assertEqual(slugify("Hello, World! It's_fine."), "hello-world-it-s-fine")

    def test_leading_and_trailing_separators_removed(self):
        self.assertEqual(slugify("  --Hello World!!  "), "hello-world")

    def test_digits_are_kept(self):
        self.assertEqual(slugify("Top 10 Tips for 2026"), "top-10-tips-for-2026")

    def test_only_allowed_characters_in_output(self):
        result = slugify("Ünïcode, émojis 😀 & symbols #1 @home")
        self.assertRegex(result, r"^[a-z0-9-]*$")
        self.assertEqual(result, "n-code-mojis-symbols-1-home")

    def test_non_ascii_letters_are_not_transliterated(self):
        self.assertEqual(slugify("Café Au Lait"), "caf-au-lait")

    def test_no_double_hyphens_in_output(self):
        self.assertNotIn("--", slugify("a - - b"))

    def test_empty_string_gives_empty_slug(self):
        self.assertEqual(slugify(""), "")

    def test_no_letters_or_digits_gives_empty_slug(self):
        self.assertEqual(slugify("!!! ---"), "")
        self.assertEqual(slugify("   "), "")
        self.assertEqual(slugify("???"), "")


if __name__ == "__main__":
    unittest.main()

import unittest

from slug import slugify


class SlugifyTests(unittest.TestCase):
    def test_example_hello_world(self):
        self.assertEqual(slugify("Hello World"), "hello-world")

    def test_lowercases_input(self):
        self.assertEqual(slugify("PYTHON 3"), "python-3")

    def test_keeps_digits(self):
        self.assertEqual(slugify("Version 2.0"), "version-2-0")

    def test_collapses_runs_of_separators_to_single_hyphen(self):
        self.assertEqual(slugify("a   b --- c!!!d"), "a-b-c-d")

    def test_strips_leading_and_trailing_hyphens(self):
        self.assertEqual(slugify("  -- Hello, World! --  "), "hello-world")

    def test_non_ascii_letters_act_as_separators(self):
        self.assertEqual(slugify("Café Au Lait"), "caf-au-lait")

    def test_output_only_contains_allowed_characters(self):
        result = slugify("Mix of ÀÉ, 123 & symbols #$%!")
        self.assertRegex(result, r"^[a-z0-9]+(-[a-z0-9]+)*$")

    def test_empty_string_gives_empty_slug(self):
        self.assertEqual(slugify(""), "")

    def test_no_letters_or_digits_gives_empty_slug(self):
        self.assertEqual(slugify("!!! ---"), "")


if __name__ == "__main__":
    unittest.main()

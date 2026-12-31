import unittest

from slug import slugify


class TestSlugify(unittest.TestCase):
    def test_example_hello_world(self):
        self.assertEqual(slugify("Hello World"), "hello-world")

    def test_lowercases_output(self):
        self.assertEqual(slugify("PYTHON Rocks"), "python-rocks")

    def test_single_word(self):
        self.assertEqual(slugify("Hello"), "hello")

    def test_joins_words_with_single_hyphens_for_runs_of_spaces(self):
        self.assertEqual(slugify("a    b"), "a-b")

    def test_punctuation_between_words_becomes_one_hyphen(self):
        self.assertEqual(slugify("Hello, World!"), "hello-world")
        self.assertEqual(slugify("a--b"), "a-b")
        self.assertEqual(slugify("a . , ! b"), "a-b")

    def test_no_leading_or_trailing_hyphens(self):
        self.assertEqual(slugify("  Hello World  "), "hello-world")
        self.assertEqual(slugify("-- Hello --"), "hello")
        self.assertEqual(slugify("!Hello!"), "hello")

    def test_digits_are_kept(self):
        self.assertEqual(slugify("Version 2.0"), "version-2-0")
        self.assertEqual(slugify("Top 10 list"), "top-10-list")

    def test_only_a_to_z_digits_and_hyphens_in_output(self):
        result = slugify("Mixed: Ünïcode, symbols @#$% and 42!")
        self.assertRegex(result, r"^[a-z0-9-]*$")

    def test_non_ascii_letters_are_not_kept(self):
        self.assertEqual(slugify("Café"), "caf")

    def test_title_with_no_letters_or_digits_is_empty(self):
        self.assertEqual(slugify("!!!"), "")
        self.assertEqual(slugify("   "), "")
        self.assertEqual(slugify("-- ... --"), "")

    def test_empty_string_is_empty(self):
        self.assertEqual(slugify(""), "")


if __name__ == "__main__":
    unittest.main()

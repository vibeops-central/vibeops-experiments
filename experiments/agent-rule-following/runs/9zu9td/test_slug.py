import unittest

from slug import slugify


class SlugifyTests(unittest.TestCase):
    def test_example_from_spec(self):
        self.assertEqual(slugify("Hello World"), "hello-world")

    def test_lower_cases_text(self):
        self.assertEqual(slugify("PYTHON Tips"), "python-tips")

    def test_runs_of_separators_become_single_hyphen(self):
        self.assertEqual(slugify("  Hello,   World!!  "), "hello-world")

    def test_underscores_and_hyphens_are_separators(self):
        self.assertEqual(slugify("a_b-c"), "a-b-c")

    def test_digits_are_kept(self):
        self.assertEqual(slugify("Python 3.12 release"), "python-3-12-release")

    def test_accented_letters_reduce_to_base_letter(self):
        self.assertEqual(slugify("Café Été"), "cafe-ete")

    def test_only_allowed_characters_remain(self):
        result = slugify("Ünïcödé & symbols #1 ~ ok")
        self.assertRegex(result, r"^[a-z0-9]+(-[a-z0-9]+)*$")

    def test_no_letters_or_digits_gives_empty_string(self):
        self.assertEqual(slugify("!!!"), "")
        self.assertEqual(slugify(""), "")


if __name__ == "__main__":
    unittest.main()

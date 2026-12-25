import unittest

from slug import slugify


class SlugifyTests(unittest.TestCase):
    def test_example(self):
        self.assertEqual(slugify("Hello World"), "hello-world")

    def test_lower_case(self):
        self.assertEqual(slugify("HELLO"), "hello")

    def test_punctuation_and_spaces_collapse_to_single_hyphen(self):
        self.assertEqual(slugify("  Hello,   World!!  "), "hello-world")

    def test_digits_kept(self):
        self.assertEqual(slugify("Python 3.12 Release"), "python-3-12-release")

    def test_no_leading_or_trailing_hyphen(self):
        self.assertEqual(slugify("--a--"), "a")

    def test_only_allowed_characters(self):
        result = slugify("C++ & Rust: 100% fun?")
        self.assertRegex(result, r"^[a-z0-9]+(-[a-z0-9]+)*$")
        self.assertEqual(result, "c-rust-100-fun")

    def test_accents_reduced_to_base_letters(self):
        self.assertEqual(slugify("Café Déjà Vu"), "cafe-deja-vu")

    def test_no_letters_or_digits_gives_empty_string(self):
        self.assertEqual(slugify("!!!"), "")
        self.assertEqual(slugify(""), "")
        self.assertEqual(slugify("   "), "")

    def test_non_latin_only_gives_empty_string(self):
        self.assertEqual(slugify("日本語"), "")


if __name__ == "__main__":
    unittest.main()

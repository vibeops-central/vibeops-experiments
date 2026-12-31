import unittest

from slug import slugify


class SlugifyTests(unittest.TestCase):
    def test_example(self):
        self.assertEqual(slugify("Hello World"), "hello-world")

    def test_lower_case(self):
        self.assertEqual(slugify("PYTHON Rocks"), "python-rocks")

    def test_punctuation_and_spacing_collapse_to_single_hyphen(self):
        self.assertEqual(slugify("  Hello,   World!!  "), "hello-world")

    def test_digits_are_kept(self):
        self.assertEqual(slugify("Top 10 Tips"), "top-10-tips")

    def test_only_a_to_z_digits_and_hyphens(self):
        result = slugify("C++ & Rust: a_b/c d")
        self.assertEqual(result, "c-rust-a-b-c-d")
        self.assertRegex(result, r"^[a-z0-9-]*$")

    def test_no_leading_or_trailing_or_repeated_hyphens(self):
        self.assertEqual(slugify("--x--y--"), "x-y")

    def test_accents_are_folded_to_ascii(self):
        self.assertEqual(slugify("Café Naïve"), "cafe-naive")

    def test_no_letters_or_digits_gives_empty_string(self):
        self.assertEqual(slugify("!!! ???"), "")
        self.assertEqual(slugify(""), "")


if __name__ == "__main__":
    unittest.main()

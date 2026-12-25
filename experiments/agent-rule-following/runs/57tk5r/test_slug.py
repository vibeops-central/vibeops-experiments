import unittest

from slug import slugify


class SlugifyTests(unittest.TestCase):
    def test_example_from_spec(self):
        self.assertEqual(slugify("Hello World"), "hello-world")

    def test_result_is_lower_case(self):
        self.assertEqual(slugify("PYTHON Rocks"), "python-rocks")

    def test_multiple_spaces_become_one_hyphen(self):
        self.assertEqual(slugify("one     two"), "one-two")

    def test_punctuation_between_words_becomes_one_hyphen(self):
        self.assertEqual(slugify("Hello, World!"), "hello-world")
        self.assertEqual(slugify("a___b"), "a-b")
        self.assertEqual(slugify("a--b"), "a-b")

    def test_existing_hyphen_is_kept_single(self):
        self.assertEqual(slugify("well-known fact"), "well-known-fact")

    def test_no_leading_or_trailing_hyphens(self):
        self.assertEqual(slugify("  --Hello World--  "), "hello-world")
        self.assertEqual(slugify("(Draft)"), "draft")

    def test_only_a_to_z_digits_and_hyphens(self):
        result = slugify("C++ & Python 3.12 <rocks> @home #1")
        self.assertEqual(result, "c-python-3-12-rocks-home-1")
        for ch in result:
            self.assertTrue(ch in "abcdefghijklmnopqrstuvwxyz0123456789-", ch)

    def test_accents_reduce_to_base_letters(self):
        self.assertEqual(slugify("Café Crème"), "cafe-creme")

    def test_other_non_ascii_characters_act_as_separators(self):
        self.assertEqual(slugify("Søren"), "s-ren")
        self.assertEqual(slugify("東京 tower"), "tower")

    def test_digits_are_kept(self):
        self.assertEqual(slugify("Top 10 Tips"), "top-10-tips")
        self.assertEqual(slugify("2026"), "2026")

    def test_title_without_letters_or_digits_is_empty(self):
        self.assertEqual(slugify(""), "")
        self.assertEqual(slugify("   "), "")
        self.assertEqual(slugify("!!! --- ???"), "")


if __name__ == "__main__":
    unittest.main()

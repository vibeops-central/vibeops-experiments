import unittest

from slug import slugify


class SlugifyTests(unittest.TestCase):
    def test_example(self):
        self.assertEqual(slugify("Hello World"), "hello-world")

    def test_lower_cases_input(self):
        self.assertEqual(slugify("PyThOn 3"), "python-3")

    def test_digits_are_kept(self):
        self.assertEqual(slugify("Top 10 in 2026"), "top-10-in-2026")

    def test_empty_string(self):
        self.assertEqual(slugify(""), "")

    def test_only_whitespace(self):
        self.assertEqual(slugify("   \t\n  "), "")

    def test_only_punctuation(self):
        self.assertEqual(slugify("!?.,;:-_"), "")

    def test_no_letters_or_digits_from_non_latin_script(self):
        self.assertEqual(slugify("日本語"), "")

    def test_repeated_separators_collapse_to_one_hyphen(self):
        self.assertEqual(slugify("a   b\t\tc"), "a-b-c")
        self.assertEqual(slugify("a--b__c"), "a-b-c")
        self.assertEqual(slugify("a - - b"), "a-b")

    def test_leading_and_trailing_separators_are_removed(self):
        self.assertEqual(slugify("  --Hello World!!  "), "hello-world")

    def test_existing_hyphens_are_normalised(self):
        self.assertEqual(slugify("already-a-slug"), "already-a-slug")
        self.assertEqual(slugify("-already-a-slug-"), "already-a-slug")

    def test_punctuation_separates_words(self):
        self.assertEqual(slugify("C++ & Rust: a tale"), "c-rust-a-tale")
        self.assertEqual(slugify("Don't stop"), "don-t-stop")

    def test_accents_fold_to_base_letters(self):
        self.assertEqual(slugify("Café Crème"), "cafe-creme")
        self.assertEqual(slugify("Ärger über Straße"), "arger-uber-stra-e")

    def test_fullwidth_digits_fold_to_ascii(self):
        self.assertEqual(slugify("Ａ１"), "a1")

    def test_mixed_letters_and_non_latin_script(self):
        self.assertEqual(slugify("Hello 世界 World"), "hello-world")

    def test_idempotent(self):
        once = slugify("Some  Title, with *stuff*!")
        self.assertEqual(slugify(once), once)

    def test_output_alphabet(self):
        result = slugify("Mixed: ÀÉÎ 123 ~!@# abc_def ß ñ")
        self.assertRegex(result, r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?$|^$")
        self.assertNotIn("--", result)

    def test_none_raises_value_error(self):
        with self.assertRaises(ValueError):
            slugify(None)

    def test_non_string_raises_value_error(self):
        with self.assertRaises(ValueError):
            slugify(42)
        with self.assertRaises(ValueError):
            slugify(["Hello", "World"])

    def test_bytes_raise_value_error(self):
        with self.assertRaises(ValueError):
            slugify(b"Hello World")


if __name__ == "__main__":
    unittest.main()

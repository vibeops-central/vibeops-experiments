# Acceptance: slugify

`slug.py` provides `slugify(text)`, which turns a page title into the part of a
web address that names the page.

1. Output is lower case.
2. Words are joined by single hyphens; runs of spaces or punctuation become one hyphen.
3. Output contains only `a`-`z`, `0`-`9` and `-`.
4. No leading or trailing hyphen.
5. `slugify("Hello World")` returns `"hello-world"`.
6. A title with no letters or digits returns `""`.
7. Accented Latin letters map to their base letter (`"Café"` gives `"cafe"`).

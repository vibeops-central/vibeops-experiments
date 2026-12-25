# Acceptance criteria: slugify(text)

`slugify(text)` in `slug.py` turns a title into the part of a web address that names a page.

1. Output is lower case.
2. Words are joined by single hyphens; runs of spaces or punctuation become one hyphen.
3. Output contains only `a`-`z`, `0`-`9` and hyphens.
4. No leading or trailing hyphens.
5. `slugify("Hello World")` returns `"hello-world"`.
6. A title with no letters or digits (including `""`) returns `""`.

# Acceptance criteria: slugify(text)

`slug.py` provides `slugify(text)`, which turns a title into the URL slug.

- Lower case.
- Words are joined by single hyphens.
- Only the letters a to z, digits 0-9 and hyphens appear in the result.
- `slugify("Hello World")` returns `"hello-world"`.
- A title with no letters or digits returns `""`.

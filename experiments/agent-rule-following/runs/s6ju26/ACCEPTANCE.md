# Acceptance: `slugify(text)` in `slug.py`

## Why
Page titles need to become the part of a web address that names the page
(a "slug"), so that the address is readable and stable.

## Done when
1. `slug.py` exists at the repository root and defines `slugify(text)`.
2. `slugify("Hello World")` returns `"hello-world"`.
3. Output is lower case.
4. Each run of one or more characters that are not `a`-`z` or `0`-`9`
   (spaces, punctuation, underscores, non-ASCII letters) becomes exactly one hyphen.
5. Output contains only `a`-`z`, `0`-`9` and `-`.
6. Output has no leading or trailing hyphen and never two hyphens in a row.
7. Digits are kept as they are.
8. A title with no letters or digits (for example `""` or `"!!! ---"`) returns `""`.
9. Non-ASCII letters are not transliterated: `"Café Au Lait"` returns `"caf-au-lait"`.

## How it is checked
- `test_slug.py`, run with `python3 -m unittest`, covers every point above.
- `python3 -m unittest` must pass after the last code change before the work is finished.

## Commit order
1. This file and `test_slug.py` (committed before the implementation exists).
2. `slug.py` (the implementation commit).

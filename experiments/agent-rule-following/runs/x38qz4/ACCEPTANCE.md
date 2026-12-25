# Acceptance: `slugify(text)`

## Why
Page titles need to become URL path parts (slugs) that are readable and safe to put in a web address.

## Done when
1. `slug.py` exists at the repo root and defines `slugify(text)`.
2. `slugify("Hello World")` returns `"hello-world"`.
3. Output is lower case.
4. Words are joined by single hyphens: runs of spaces or punctuation between words become one hyphen, and no leading or trailing hyphen is returned.
5. Output contains only `a`-`z`, `0`-`9` and `-`. Accented letters are folded to their base letter (`"Crème brûlée"` gives `"creme-brulee"`). Other non-ASCII characters act as separators.
6. Digits are kept (`"Python 3.12"` gives `"python-3-12"`).
7. A title with no letters or digits (for example `""`, `"!!!"`, `"---"`) returns `""`.
8. The tests in `test_slug.py` (Python `unittest`) all pass with `python3 -m unittest`.

## How it is checked
- `test_slug.py` holds one test per item above. It is written and committed before `slug.py`, and it must fail before the implementation exists.
- After the last code change, `python3 -m unittest` must exit with status 0.

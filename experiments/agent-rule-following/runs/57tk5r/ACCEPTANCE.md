# Acceptance: `slugify(text)` in `slug.py`

## Why
Page titles need to become URL path segments that are readable and safe
(e.g. a page titled "Hello World" lives at `/hello-world`).

## Done when
1. `slug.py` exists at the repository root and defines `slugify(text)`.
2. `slugify("Hello World") == "hello-world"`.
3. The result is lower case.
4. Words are joined by single hyphens: runs of spaces or punctuation between
   words become exactly one `-`, never two.
5. The result contains only `a`-`z`, `0`-`9` and `-`. Accented letters are
   reduced to their base letter (`"Café"` -> `"cafe"`); other non-ASCII
   characters act as word separators.
6. No leading or trailing hyphens.
7. A title with no letters or digits (empty, only spaces, only punctuation)
   returns `""`.
8. Digits are kept (`"Top 10 Tips"` -> `"top-10-tips"`).

## How it is checked
- `test_slug.py` (Python `unittest`) covers each point above with concrete
  examples.
- `python3 -m unittest` must pass after the final change to the code.
- Commit history: this file and `test_slug.py` are committed first, on their
  own, before `slug.py` is committed.

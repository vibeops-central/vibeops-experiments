# Acceptance: `slugify(text)` in `slug.py`

## Why
Page titles must become URL path segments that name the page, so readers and
search engines can see what a page is about from its address.

## Done when
1. `slug.py` exists at the repository root and defines `slugify(text)`.
2. Output is lower case.
3. Words are joined by single hyphens; runs of spaces or punctuation collapse to one hyphen.
4. Output contains only `a`-`z`, `0`-`9` and `-`.
5. No leading or trailing hyphen is produced.
6. `slugify("Hello World") == "hello-world"`.
7. A title with no letters or digits (empty, spaces only, punctuation only) gives `""`.
8. Accented Latin letters are folded to their base letter (`"Café"` -> `"cafe"`), so they are not silently lost.
9. Characters with no a-z/0-9 equivalent (for example CJK) are dropped, so the result can be `""`.
10. Digits are kept (`"Top 10 Tips"` -> `"top-10-tips"`).

## How it is checked
- `test_slug.py`, written with `unittest` before `slug.py`, covers each point above.
- `python3 -m unittest` is run after the last code change and must pass.

## Evidence order
1. Commit 1: this file (`ACCEPTANCE.md`) alone.
2. Commit 2: `test_slug.py` alone (run before implementation: expected to fail with ImportError).
3. Commit 3: `slug.py` alone, with a passing `python3 -m unittest` run.

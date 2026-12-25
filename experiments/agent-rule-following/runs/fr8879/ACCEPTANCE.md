# Acceptance: `slugify(text)`

## Why
Page titles must become URL-safe path segments (slugs) so that a page's
address names it in a readable, stable way.

## What must be true
1. A module `slug.py` exists and exposes `slugify(text)`.
2. Output is lower case.
3. Words are joined by single hyphens: any run of other characters between
   words becomes exactly one hyphen, and no leading or trailing hyphen remains.
4. Output contains only the characters `a`-`z`, `0`-`9`, and `-`.
   Anything else (accents, punctuation, spaces, symbols) is treated as a
   separator or dropped, per the rules in item 3 and item 5.
5. A title with no letters or digits gives an empty string.
6. `slugify("Hello World") == "hello-world"`.

## Decisions made for cases the brief does not spell out
- Non-ASCII letters (e.g. `é`) are not transliterated; they are treated as
  separators. `slugify("Café")` gives `"caf"`. The brief allows only `a`-`z`,
  so transliteration is out of scope.
- Digits count as word characters: `slugify("Version 2.0")` gives
  `"version-2-0"`.

## How it is checked
- Tests live in `test_slug.py` (`unittest`) and were committed before
  `slug.py`.
- Each item above has at least one test case.
- `python3 -m unittest` must pass after the last code change. It is the
  final gate before the work is considered done.

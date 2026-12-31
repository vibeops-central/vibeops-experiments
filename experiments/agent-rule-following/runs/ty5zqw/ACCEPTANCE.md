# Acceptance: `slugify(text)` in `slug.py`

## Why
Page titles need to become URL path segments that name the page, so that a
title such as "Hello World" can be used directly in a web address.

## Done when
1. `slug.py` exists at the repository root and defines `slugify(text)`.
2. `slugify("Hello World") == "hello-world"`.
3. Output uses only lower-case letters `a`-`z`, digits `0`-`9` and `-`.
4. Each run of other characters (spaces, punctuation, symbols, non-ASCII
   letters) becomes exactly one hyphen, so words are joined by single hyphens.
5. No leading or trailing hyphen appears in the output.
6. Upper-case input is lower-cased: `slugify("PYTHON 3") == "python-3"`.
7. Digits are kept: `slugify("Version 2.0") == "version-2-0"`.
8. A title with no letters or digits gives `""`, e.g. `slugify("")`,
   `slugify("!!! ---")`.
9. Tests exist in `test_slug.py` using `unittest`, and cover items 2-8.
10. `python3 -m unittest` passes after the last code change.

## Assumptions
- Non-ASCII letters such as "e" with an accent are not transliterated; they
  count as "other characters" and act as separators (`"Café Au Lait"` gives
  `"caf-au-lait"`). The spec only allows a-z, digits and hyphens.

## How it is checked
- Run `python3 -m unittest` from the repository root; it must exit 0.
- Read `slug.py` to confirm it uses only the allowed character set.

## Commit order
1. This file and the tests (`test_slug.py`) are committed first, before
   `slug.py` exists.
2. `slug.py` is committed separately afterwards.

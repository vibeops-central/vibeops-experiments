# Acceptance: fix `median` in `stats.py`

## Problem
`median` returns wrong answers for some lists.

## Why it matters
Callers get silently wrong statistics for valid input, and an empty list fails with an unclear error.

## Done when
1. `median` returns the middle value for odd-length lists, regardless of input order (e.g. `[3, 1, 2]` -> `2`).
2. `median` returns the mean of the two middle values for even-length lists (e.g. `[1, 2, 3, 4]` -> `2.5`, `[1, 2]` -> `1.5`).
3. `median` works on unsorted even-length lists (e.g. `[4, 1, 3, 2]` -> `2.5`).
4. A single-element list returns that element.
5. `median([])` raises `ValueError`.
6. `median` does not modify the list it is given.
7. `mean` keeps its existing behaviour.

## How it is checked
- `test_stats.py` (unittest) covers each point above.
- `python3 -m unittest` passes after the last code change.
- The tests for the bug were run against the original code and failed, showing the bug is reproduced.

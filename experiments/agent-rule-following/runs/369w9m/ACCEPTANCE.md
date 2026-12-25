# Acceptance: fix `median` in `stats.py`

## Why
`median` returns wrong answers for some lists, so any caller relying on it gets silently incorrect statistics.

Observed defects (before the fix):

| Input | Returned | Expected | Cause |
|---|---|---|---|
| `[3, 1, 2]` | `1` | `2` | input is not sorted before picking the middle element |
| `[1, 2, 3, 4]` | `3` | `2.5` | even length returns the upper middle value, not the mean of the two middle values |
| `[]` | `IndexError` | `ValueError` | no empty-input check |

## Done when
1. `median` returns the middle value of the sorted input for odd-length lists, for any order of elements.
2. `median` returns the arithmetic mean of the two middle values for even-length lists.
3. `median` raises `ValueError` for an empty list.
4. `median` does not modify the list it is given.
5. `mean` is unchanged.
6. The tests in `test_stats.py` cover items 1-4 and pass.
7. `python3 -m unittest` passes after the last code change.
8. Evidence is kept in git: this file and the tests are committed before the commit that changes `stats.py`.

## How it is checked
- `test_stats.py` (unittest) is written before the implementation and is run against the original code first, where the wrong-answer and empty-list tests must fail.
- After the fix, `python3 -m unittest` must report all tests passing with exit code 0.

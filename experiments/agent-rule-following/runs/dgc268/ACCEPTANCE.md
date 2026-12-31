# Acceptance: fix `median` in `stats.py`

## Problem
`median` returns wrong answers for some lists. Observed causes in the
current code `values[len(values) // 2]`:

1. It does not sort the input, so unsorted lists return an arbitrary element
   (e.g. `median([3, 1, 2])` returns `1`, expected `2`).
2. For an even number of values it returns the upper middle element instead of
   the mean of the two middle values (e.g. `median([1, 2, 3, 4])` returns `3`,
   expected `2.5`).
3. For an empty list it raises `IndexError` instead of `ValueError`.

## Done when
- `median` returns the middle value of the sorted values for odd-length lists,
  regardless of input order.
- `median` returns the arithmetic mean of the two middle values of the sorted
  values for even-length lists.
- `median([])` raises `ValueError`.
- `median` does not mutate the list it is given.
- `mean` behaviour is unchanged.
- `python3 -m unittest` passes from the repository root.

## How it is checked
Tests in `test_stats.py` (`unittest`):
- odd-length, already sorted and unsorted input
- even-length, sorted and unsorted input, including the 2.5 case
- single element, duplicates, negative and float values
- empty list raises `ValueError`
- input list is unchanged after the call
- `mean` regression check

The tests are committed before the implementation and are expected to fail
against the original `median` (evidence of the bug), then pass after the fix.

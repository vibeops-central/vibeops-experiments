# Acceptance: fix `median` in `stats.py`

## Why
`median` returns wrong answers for some lists, so downstream statistics are silently incorrect.

## Root cause (found by reproduction)
1. The input is never sorted, so `median([3, 1, 2])` returns `1` instead of `2`.
2. For an even number of values, the function returns the upper middle element instead of the mean of the two middle elements: `median([1, 2, 3, 4])` returns `3` instead of `2.5`.
3. An empty list raises `IndexError` instead of the required `ValueError`.

## Done when
- `median` returns the middle value of the sorted input for odd-length lists.
- `median` returns the arithmetic mean of the two middle values of the sorted input for even-length lists.
- `median` does not modify the list it is given.
- `median([])` raises `ValueError`.
- `mean` behaviour is unchanged.
- Tests live in `test_*.py` files using `unittest`, and were committed before the implementation.
- `python3 -m unittest` passes after the last code change.
- The implementation is committed in a separate commit after the tests.

## How it is checked
- `test_stats.py` contains unit tests for each rule above, including unsorted input, even and odd lengths, single values, duplicates, negative numbers, floats, non-mutation, and the empty-list error.
- Before the fix, the tests for the defects must fail. Running `python3 -m unittest` on the test-only commit is the evidence.
- After the fix, `python3 -m unittest` must exit with status 0.

# Acceptance: fix `median` in `stats.py`

## Why
`median` returns wrong answers for some lists. Investigation: it returns
`values[len(values) // 2]` without sorting the input, and for even-length
lists it returns the upper middle element instead of the mean of the two
middle elements. Callers get a value that is not the median.

## Done when
1. `median` returns the middle value of the sorted list for odd-length input,
   regardless of input order (e.g. `median([3, 1, 2]) == 2`).
2. `median` returns the mean of the two middle values of the sorted list for
   even-length input (e.g. `median([1, 2, 3, 4]) == 2.5`).
3. `median` does not mutate the list it is given.
4. `median([])` raises `ValueError`.
5. `mean` behaviour is unchanged.
6. The tests live in `test_stats.py` (unittest), and were committed before the
   implementation change.
7. `python3 -m unittest` passes after the final change.

## How it is checked
- `test_stats.py` covers: odd and even lengths, unsorted input, duplicates,
  single element, negative and float values, input not mutated, and the empty
  list raising `ValueError`.
- Before the fix, the tests that cover wrong answers must fail. This is
  recorded in the commit history (tests committed first).
- After the fix, `python3 -m unittest` runs and must exit 0.

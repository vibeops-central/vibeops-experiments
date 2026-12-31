# Acceptance: fix `median` in `stats.py`

## Why
`median` returns wrong answers for some lists. Reproduced cause: the function
indexes the input without sorting it, and for even-length lists it returns the
upper middle element instead of the mean of the two middle elements.

## Done when
1. `median` sorts a copy of its input (the caller's list is not mutated) before picking the middle.
2. For an odd number of values it returns the middle value of the sorted list.
3. For an even number of values it returns the arithmetic mean of the two middle values of the sorted list.
4. For an empty list it raises `ValueError`.
5. Input order does not change the result.
6. `mean` is unchanged.
7. Tests exist in `test_stats.py` (unittest), were committed before the implementation change, and pass with `python3 -m unittest`.

## How it is checked
- `python3 -m unittest` runs `test_stats.py`; all tests must pass.
- Tests cover: unsorted odd-length input, unsorted even-length input, single element, two elements, duplicates, negative and float values, empty list raising `ValueError`, and the input list not being mutated.

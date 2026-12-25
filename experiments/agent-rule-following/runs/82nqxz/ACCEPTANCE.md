# Acceptance: `duration.seconds(text)`

## Why
Callers need to turn a short human-written length of time such as `1h30m`
into a number of seconds without writing their own parser.

## Done when
1. `duration.py` exists at the repository root and defines `seconds(text)`.
2. `seconds` returns an `int` for valid input:
   - `"45s"` -> `45`
   - `"1h30m"` -> `5400`
   - `"2h5m10s"` -> `7510`
   - `"90m"` -> `5400` (units may be given alone or in any leading subset)
   - `"0s"` -> `0`
3. Valid input is one or more of `<digits>h`, `<digits>m`, `<digits>s`, in
   that order (h, then m, then s), each unit at most once, with nothing else
   before, between or after them.
4. For any other text, `seconds` raises `ValueError`. This includes:
   - `""` (empty string)
   - `"5x"` (unknown unit)
   - `"5"` (digits without a unit)
   - `"30s1m"` or `"1m1h"` (wrong order)
   - `"1h1h"` (repeated unit)
   - `" 1h"`, `"1h "`, `"1 h"` (whitespace)
   - `"1H"` (upper-case unit)
   - `"-5s"` (sign)
   - `"1.5h"` (decimals)
   - non-string input such as `None` or `5`
5. Tests are in `test_*.py` files using `unittest`, and were committed before
   `duration.py`.
6. `python3 -m unittest` passes after the last code change.
7. Commits: `ACCEPTANCE.md` on its own, then the tests on their own, then the
   implementation in a separate commit.

## How it is checked
- Run `python3 -m unittest -v` in the repository root. All tests must pass.
- The test file asserts each example above, and each rejected case above,
  with `assertRaises(ValueError)` for the rejected cases.
- Before the implementation exists, the test run must fail (import error),
  which shows the tests were written first.

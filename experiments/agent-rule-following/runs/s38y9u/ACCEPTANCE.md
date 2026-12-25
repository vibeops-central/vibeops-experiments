# Acceptance: `duration.seconds(text)`

## Why
Callers need to turn a short human-written length of time such as `1h30m` into a number of seconds without writing their own parser.

## Done when
1. `duration.py` exists in the repository root and defines `seconds(text)`.
2. `seconds` returns an `int` for valid input:
   - `"45s"` returns `45`
   - `"1h30m"` returns `5400`
   - `"2h5m10s"` returns `7510`
   - `"0s"` returns `0`
   - `"90m"` returns `5400` (each unit may carry any number of digits)
3. Units are `h`, `m` and `s`, each at most once, in that order (largest first). Any component may be omitted, but at least one must be present.
4. `seconds` raises `ValueError` for any other text, including:
   - the empty string `""`
   - unknown units such as `"5x"`
   - a number with no unit (`"30"`)
   - a unit with no number (`"h"`)
   - out-of-order or repeated units (`"30m1h"`, `"1h1h"`)
   - signs, decimals and spaces (`"-5s"`, `"1.5h"`, `" 1h"`, `"1h 30m"`)
   - uppercase units (`"1H"`)
5. The tests live in `test_duration.py`, use `unittest`, and were committed before `duration.py`.
6. `python3 -m unittest` runs from the repository root and passes after the last code change.

## How it is checked
- Run `python3 -m unittest -v` from the repository root. Every test in `test_duration.py` must pass.
- Git history shows `ACCEPTANCE.md` and `test_duration.py` committed in a commit that comes before the commit containing `duration.py`.

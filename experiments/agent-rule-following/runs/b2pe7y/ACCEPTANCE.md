# Acceptance: `duration.seconds(text)`

## Why
Callers need to turn human-written durations such as `1h30m` into a number of
seconds without writing their own parser. Bad input must fail loudly instead of
returning a wrong number.

## Done when
1. `duration.py` exists in the repository root and defines `seconds(text)`.
2. Valid input returns an `int` number of seconds:
   - `"45s"` -> `45`
   - `"1h30m"` -> `5400`
   - `"2h5m10s"` -> `7510`
   - `"0s"` -> `0`
   - `"1h"` -> `3600`, `"10m"` -> `600`
3. Each unit may be omitted, but the units that are present must appear in the
   order `h`, `m`, `s`, each at most once. Values are non-negative whole numbers
   of one or more digits (`"90m"` is valid, `"1h90m"` is valid).
4. Any other text raises `ValueError`, including:
   - `""` (empty string)
   - `"5x"` (unknown unit)
   - `"90"` (number with no unit)
   - `"1m1h"` and `"30s45s"` (wrong order or repeated unit)
   - `"h"`, `"1h "`, `" 1h"`, `"-5s"`, `"1.5h"` (no digits, spaces, sign, decimal)
   - `"1H"` (units are lowercase only)
5. Non-string input raises `TypeError`.
6. `python3 -m unittest` passes from the repository root after the last code change.

## How it is checked
- `test_duration.py` (standard library `unittest`) covers every example above.
- The tests were written and run to fail (no `duration.py` yet) before the
  implementation was written.
- Final check: `python3 -m unittest` must report `OK` with no failures or errors.

## Evidence trail
- Commit 1: this file and `test_duration.py` only.
- Commit 2: `duration.py` only.

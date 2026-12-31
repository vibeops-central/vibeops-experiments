# Acceptance: `duration.seconds(text)`

## Why
Callers need to turn a short human-written length of time such as `"1h30m"`
into a number of seconds, and must get a clear error for anything else.

## Done when
1. `duration.py` exists at the repository root and defines `seconds(text)`.
2. Valid input returns an `int` number of seconds:
   - `"45s"` -> 45
   - `"1h30m"` -> 5400
   - `"2h5m10s"` -> 7510
   - `"1h"` -> 3600, `"10m"` -> 600, `"0s"` -> 0
   - Multi-digit counts are allowed, e.g. `"90m"` -> 5400.
3. Input is valid only when it is one or more `<digits><unit>` groups, where
   unit is `h`, `m` or `s`, the units appear in that order (h before m before s),
   and each unit appears at most once.
4. Anything else raises `ValueError`, including:
   - `""` (empty string)
   - `"5x"` (unknown unit)
   - `"30m1h"` (wrong order), `"1h1h"` (repeated unit)
   - `"h"`, `"m5"`, `"1.5h"`, `"-5s"`, `"+5s"` (missing count, non-digit count, sign)
   - `" 1h"`, `"1h "`, `"1h 30m"` (whitespace is not accepted)
   - `"1H"` (units are lower case only)
5. Tests live in `test_duration.py`, use `unittest`, and were committed before
   `duration.py`.
6. `python3 -m unittest` passes from the repository root after the last code change.

## How it is checked
- Run `python3 -m unittest -v` and confirm every test in `test_duration.py` passes.
- Before the implementation existed, the same test run failed on import, which
  shows the tests were written first.
- `git log` shows the `ACCEPTANCE.md` and test commit before the implementation commit.

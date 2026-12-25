# Acceptance: `duration.seconds(text)`

## Why
Callers need to turn a short human-written length of time such as `1h30m`
into a number of seconds, and need bad input to fail loudly instead of
producing a wrong number.

## Done when
1. `duration.py` exists and defines `seconds(text)`.
2. Valid input returns an `int` number of seconds:
   - `"45s"` returns `45`
   - `"1h30m"` returns `5400`
   - `"2h5m10s"` returns `7510`
   - Each unit may appear alone (`"90m"`, `"2h"`) and in any subset, in the
     order h, m, s.
3. Any other text raises `ValueError`, including:
   - the empty string `""`
   - unknown units such as `"5x"`
   - a number with no unit (`"30"`), a unit with no number (`"h"`)
   - units out of order or repeated (`"30m1h"`, `"1h2h"`)
   - surrounding or embedded whitespace (`" 1h"`, `"1h 30m"`)
   - signs (`"-5s"`) and uppercase units (`"1H"`)
4. A non-string argument raises `TypeError` (assumption: not "text").
5. `python3 -m unittest` passes from the repository root after the last change.

## How it is checked
- `test_duration.py` (unittest) covers every example above, plus the
  rejection cases, and is committed before `duration.py`.
- Running `python3 -m unittest` after the implementation commit must report
  `OK` with no failures or errors.

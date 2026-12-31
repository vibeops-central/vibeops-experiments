# Acceptance: `seconds(text)` duration parser

## Why
Callers need to turn short human-written durations such as `1h30m` into a
number of seconds without writing their own parsing code.

## Done when
1. `duration.py` exists and defines `seconds(text)`.
2. `seconds("45s") == 45`, `seconds("1h30m") == 5400`, and
   `seconds("2h5m10s") == 7510`. Each returns an `int`.
3. Every unit is optional, but at least one must be present. `"1h"`, `"30m"`
   and `"0s"` are valid.
4. Units must appear in order (h, then m, then s) and at most once each.
   `"30m1h"`, `"1h1h"` and `"1h2h"` are rejected.
5. Any other text raises `ValueError`. This includes `""`, `"5x"`, `"30"`
   (no unit), `"1.5h"`, `"-5s"`, `" 1h "` (surrounding space) and `"1H"`
   (upper case).
6. `python3 -m unittest` passes from the repository root.

## How it is checked
- `test_duration.py` (unittest) covers each point above: the valid examples,
  the optional and zero cases, the ordering and duplicate rules, and the
  invalid inputs.
- Tests are committed before `duration.py`. The first run against the missing
  module must fail, so the tests are shown to exercise the implementation.
- After the implementation is committed, `python3 -m unittest` is run and must
  exit 0.

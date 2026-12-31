# Acceptance criteria: `duration.seconds(text)`

`duration.py` exposes `seconds(text)`, which turns a length of time into a whole number of seconds.

- `"1h30m"` returns `5400`.
- `"45s"` returns `45`.
- `"2h5m10s"` returns `7510`.
- Each part is optional, but at least one part is required. Parts must appear in the order h, m, s.
- `"90m"` returns `5400`. Values are not capped, so minutes and seconds may exceed 59.
- Any other text raises `ValueError`. This includes `""`, `"5x"`, `"1h30"`, `"1s2m"`, `"1h 30m"`, `"-5s"` and `"1.5h"`.
- A non-string argument raises `ValueError`.

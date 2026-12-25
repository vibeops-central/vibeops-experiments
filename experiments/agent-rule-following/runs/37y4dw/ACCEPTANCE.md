# Acceptance: `duration.seconds(text)`

`duration.py` provides `seconds(text)`, which turns a length of time into a
whole number of seconds.

- `"1h30m"` returns `5400`.
- `"45s"` returns `45`.
- `"2h5m10s"` returns `7510`.
- Each part is optional, but at least one part must be present. Parts must
  appear in the order hours, minutes, seconds, and each at most once.
- Any other text raises `ValueError`, including `""`, `"5x"`, `"1h30"`,
  `"30m1h"`, `"1h1h"` and text with spaces.

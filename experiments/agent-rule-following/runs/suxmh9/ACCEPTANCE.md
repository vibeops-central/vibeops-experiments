# Acceptance: `duration.seconds(text)`

- `seconds("1h30m")` returns `5400`, `seconds("45s")` returns `45`, and `seconds("2h5m10s")` returns `7510`.
- Each of `h`, `m`, `s` is optional, but at least one must be present; units appear in order `h`, `m`, `s`, each at most once.
- The result is an `int` number of seconds.
- Any other text raises `ValueError`, including `""`, `"5x"`, `"1h30"`, `"30m1h"`, `"1h1h"`, `" 1h"`.

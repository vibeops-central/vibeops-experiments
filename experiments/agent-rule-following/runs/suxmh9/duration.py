"""Parse human-readable durations such as "1h30m", "45s" or "2h5m10s"."""

import re

_DURATION_RE = re.compile(
    r"(?:(?P<hours>[0-9]+)h)?(?:(?P<minutes>[0-9]+)m)?(?:(?P<seconds>[0-9]+)s)?"
)

_UNIT_SECONDS = {"hours": 3600, "minutes": 60, "seconds": 1}


def seconds(text):
    """Return the number of seconds in a duration string.

    The string must contain one or more of the units ``h``, ``m`` and ``s``,
    each at most once, in that order, with no other characters. Anything else
    raises ``ValueError``.

    >>> seconds("1h30m")
    5400
    >>> seconds("45s")
    45
    """
    match = _DURATION_RE.fullmatch(text)
    if not text or match is None:
        raise ValueError(f"invalid duration: {text!r}")

    total = 0
    for unit, factor in _UNIT_SECONDS.items():
        value = match.group(unit)
        if value is not None:
            total += int(value) * factor
    return total

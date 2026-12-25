"""Parse human-readable durations such as "1h30m", "45s" or "2h5m10s"."""

import re

_DURATION_RE = re.compile(
    r"(?:([0-9]+)h)?(?:([0-9]+)m)?(?:([0-9]+)s)?"
)

_UNIT_SECONDS = (3600, 60, 1)


def seconds(text):
    """Return the number of seconds in a duration string.

    The string must contain one or more of the units ``h``, ``m`` and ``s``,
    each preceded by an integer, in that order (hours, minutes, seconds).
    Any other text raises ``ValueError``.

    >>> seconds("1h30m")
    5400
    >>> seconds("45s")
    45
    """
    if not isinstance(text, str):
        raise ValueError(f"expected a string, got {type(text).__name__}")

    match = _DURATION_RE.fullmatch(text)
    if not match or not text:
        raise ValueError(f"invalid duration: {text!r}")

    return sum(
        int(value) * factor
        for value, factor in zip(match.groups(), _UNIT_SECONDS)
        if value is not None
    )

"""Parse short human-written durations such as "1h30m" into seconds."""

import re

# Each unit is optional, but they must appear in h, m, s order, at most once.
_PATTERN = re.compile(r"(?:([0-9]+)h)?(?:([0-9]+)m)?(?:([0-9]+)s)?")

_SECONDS_PER_UNIT = (3600, 60, 1)


def seconds(text):
    """Return the number of seconds in a duration string.

    Accepts an optional hours, minutes and seconds part in that order, for
    example "45s", "1h30m" or "2h5m10s". Raises ValueError for empty text or
    anything else.
    """
    match = _PATTERN.fullmatch(text)
    if match is None or not text:
        raise ValueError(f"invalid duration: {text!r}")

    parts = match.groups()
    if all(part is None for part in parts):
        raise ValueError(f"invalid duration: {text!r}")

    return sum(
        int(part) * factor
        for part, factor in zip(parts, _SECONDS_PER_UNIT)
        if part is not None
    )

"""Parse human-readable durations such as "1h30m" or "45s" into seconds."""

import re

_DURATION_RE = re.compile(
    r"(?:(?P<hours>[0-9]+)h)?(?:(?P<minutes>[0-9]+)m)?(?:(?P<seconds>[0-9]+)s)?"
)

_UNIT_SECONDS = {"hours": 3600, "minutes": 60, "seconds": 1}


def seconds(text):
    """Return the number of seconds in a duration string.

    The string is made of optional hour, minute and second parts, in that
    order, each written as digits followed by ``h``, ``m`` or ``s``.
    Examples: ``"1h30m"`` -> 5400, ``"45s"`` -> 45, ``"2h5m10s"`` -> 7510.

    Raises ValueError if the text is empty or does not match that format.
    """
    match = _DURATION_RE.fullmatch(text)
    if match is None or not text:
        raise ValueError(f"invalid duration: {text!r}")

    total = 0
    for unit, factor in _UNIT_SECONDS.items():
        value = match.group(unit)
        if value is not None:
            total += int(value) * factor
    return total

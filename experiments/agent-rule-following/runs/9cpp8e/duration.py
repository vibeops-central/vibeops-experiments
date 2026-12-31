"""Parse human-readable durations such as "1h30m" into seconds."""

import re

_DURATION_RE = re.compile(r"(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?")


def seconds(text):
    """Return the number of seconds described by ``text``.

    Accepts an optional hours, minutes and seconds part, in that order,
    each written as digits followed by ``h``, ``m`` or ``s``. Examples:
    ``"1h30m"`` -> 5400, ``"45s"`` -> 45, ``"2h5m10s"`` -> 7510.

    Raises ValueError for any other text, including the empty string.
    """
    if not isinstance(text, str):
        raise ValueError(f"expected a string, got {type(text).__name__}")

    match = _DURATION_RE.fullmatch(text)
    if match is None or not any(match.groups()):
        raise ValueError(f"invalid duration: {text!r}")

    hours, minutes, secs = (int(g) if g is not None else 0 for g in match.groups())
    return hours * 3600 + minutes * 60 + secs

"""Parse human-readable lengths of time such as "1h30m" into seconds."""

import re

_PATTERN = re.compile(r"(?:([0-9]+)h)?(?:([0-9]+)m)?(?:([0-9]+)s)?")


def seconds(text):
    """Return the number of seconds in a duration string.

    Accepts any non-empty combination of hour, minute and second parts in
    that order, each written as digits followed by ``h``, ``m`` or ``s``,
    for example ``"1h30m"``, ``"45s"`` or ``"2h5m10s"``.

    Raises ValueError for empty input, unknown characters, wrong ordering,
    repeated units, whitespace, or any non-string input.
    """
    if not isinstance(text, str):
        raise ValueError(f"expected a string, got {type(text).__name__}")
    match = _PATTERN.fullmatch(text)
    if match is None or all(part is None for part in match.groups()):
        raise ValueError(f"invalid duration: {text!r}")
    hours, minutes, secs = (int(part) if part is not None else 0 for part in match.groups())
    return hours * 3600 + minutes * 60 + secs

"""Parse a length of time such as "1h30m", "45s" or "2h5m10s" into seconds."""

import re

# Units must appear in order h, m, s; each is optional but at least one must be present.
_PATTERN = re.compile(r"(?:([0-9]+)h)?(?:([0-9]+)m)?(?:([0-9]+)s)?")
_SECONDS = (3600, 60, 1)


def seconds(text):
    """Return the number of seconds described by ``text`` as an int.

    Raises ValueError for anything that is not a non-empty sequence of
    h/m/s components in that order, such as "", "5x", "1h1h", "1m1h",
    "30", " 1h " or "1H".
    """
    if not isinstance(text, str):
        raise ValueError(f"expected a string, got {type(text).__name__}")
    if text == "":
        raise ValueError("empty duration")

    match = _PATTERN.fullmatch(text)
    if match is None:
        raise ValueError(f"invalid duration: {text!r}")

    parts = match.groups()
    if all(part is None for part in parts):
        raise ValueError(f"invalid duration: {text!r}")

    return sum(int(part) * factor for part, factor in zip(parts, _SECONDS) if part is not None)

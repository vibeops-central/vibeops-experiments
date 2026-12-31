"""Parse a length of time such as "1h30m", "45s" or "2h5m10s" into seconds."""

import re

# Units must appear in the order h, m, s; each at most once; at least one present.
_PATTERN = re.compile(
    r"(?:([0-9]+)h)?(?:([0-9]+)m)?(?:([0-9]+)s)?"
)


def seconds(text):
    """Return the number of seconds in a duration string as an int.

    Accepted format: optional hours (h), minutes (m) and seconds (s), in that
    order, each given as a run of ASCII digits, with at least one unit present.
    Examples: "1h30m" -> 5400, "45s" -> 45, "2h5m10s" -> 7625.

    Raises ValueError for anything else: non-string input, the empty string,
    text with no units, unknown units, repeated or out-of-order units,
    stray separators or whitespace, and any leading/trailing characters.
    """
    if not isinstance(text, str):
        raise ValueError(f"duration must be a string, not {type(text).__name__}")
    if text == "":
        raise ValueError("duration must not be empty")

    match = _PATTERN.fullmatch(text)
    if match is None or not any(match.groups()):
        raise ValueError(f"invalid duration: {text!r}")

    hours, minutes, secs = (int(g) if g is not None else 0 for g in match.groups())
    return hours * 3600 + minutes * 60 + secs

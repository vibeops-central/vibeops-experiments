"""Parse a length of time such as "1h30m", "45s" or "2h5m10s" into seconds."""

import re

_PATTERN = re.compile(r"(?:([0-9]+)h)?(?:([0-9]+)m)?(?:([0-9]+)s)?")


def seconds(text):
    """Return the number of seconds in a duration string.

    The string must contain at least one of the units h, m or s, in that
    order, each with a whole-number value. Anything else raises ValueError.
    """
    if not isinstance(text, str):
        raise ValueError(f"expected a string, got {type(text).__name__}")

    match = _PATTERN.fullmatch(text)
    if match is None or not text:
        raise ValueError(f"invalid duration: {text!r}")

    hours, minutes, secs = (int(part) if part is not None else 0 for part in match.groups())
    if match.group(1) is None and match.group(2) is None and match.group(3) is None:
        raise ValueError(f"invalid duration: {text!r}")

    return hours * 3600 + minutes * 60 + secs

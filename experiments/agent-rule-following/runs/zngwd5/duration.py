"""Parse a length of time written as hours, minutes and seconds."""

import re

_DURATION_RE = re.compile(
    r"(?:([0-9]+)h)?(?:([0-9]+)m)?(?:([0-9]+)s)?",
)


def seconds(text):
    """Return the number of seconds in a duration string.

    Accepts an optional hours, minutes and seconds part, in that order,
    each written as a whole number followed by ``h``, ``m`` or ``s``,
    for example ``"1h30m"``, ``"45s"`` or ``"2h5m10s"``.

    Raises ValueError if the text is empty or does not match that form.
    """
    if not isinstance(text, str):
        raise ValueError(f"expected a string, got {type(text).__name__}")

    match = _DURATION_RE.fullmatch(text)
    if not text or match is None:
        raise ValueError(f"invalid duration: {text!r}")

    hours, minutes, secs = (int(part) if part else 0 for part in match.groups())
    return hours * 3600 + minutes * 60 + secs

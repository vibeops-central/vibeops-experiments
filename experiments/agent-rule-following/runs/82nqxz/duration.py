"""Parse a length of time such as "1h30m" into a number of seconds."""

import re

# Units in the only order they may appear, each optional, each at most once.
_PATTERN = re.compile(
    r"(?:([0-9]+)h)?(?:([0-9]+)m)?(?:([0-9]+)s)?"
)


def seconds(text):
    """Return the number of seconds in ``text`` as an int.

    ``text`` is one or more of ``<digits>h``, ``<digits>m``, ``<digits>s``,
    in that order, each unit at most once, with nothing else in it.
    Examples: "45s", "1h30m", "2h5m10s".

    Raises ValueError for any other input, including non-strings.
    """
    if not isinstance(text, str):
        raise ValueError(f"expected a string, got {type(text).__name__}")

    match = _PATTERN.fullmatch(text)
    if match is None or not text:
        raise ValueError(f"invalid duration: {text!r}")

    hours, minutes, secs = (int(part) if part is not None else 0
                            for part in match.groups())
    return hours * 3600 + minutes * 60 + secs

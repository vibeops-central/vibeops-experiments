import re

_DURATION = re.compile(r"(?:([0-9]+)h)?(?:([0-9]+)m)?(?:([0-9]+)s)?")


def seconds(text):
    """Return the number of seconds in a duration such as "1h30m", "45s" or "2h5m10s".

    Raises ValueError for empty or malformed text.
    """
    match = _DURATION.fullmatch(text)
    if not text or match is None:
        raise ValueError(f"invalid duration: {text!r}")
    hours, minutes, secs = (int(group) if group else 0 for group in match.groups())
    return hours * 3600 + minutes * 60 + secs

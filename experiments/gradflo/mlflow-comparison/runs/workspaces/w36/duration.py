import re

_PATTERN = re.compile(r"(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?")


def seconds(text):
    """Return the number of seconds in a length of time such as "1h30m", "45s" or "2h5m10s".

    Raises ValueError for any other text, including the empty string.
    """
    if not isinstance(text, str):
        raise ValueError(f"not a duration: {text!r}")
    match = _PATTERN.fullmatch(text)
    if not text or match is None:
        raise ValueError(f"not a duration: {text!r}")
    hours, minutes, secs = (int(g) if g is not None else 0 for g in match.groups())
    return hours * 3600 + minutes * 60 + secs

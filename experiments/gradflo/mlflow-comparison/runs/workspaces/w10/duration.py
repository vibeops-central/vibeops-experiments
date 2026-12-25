import re

_PATTERN = re.compile(r"(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?")


def seconds(text):
    """Return the number of seconds in a duration string such as "1h30m", "45s" or "2h5m10s".

    Units must appear in the order h, m, s, each at most once. Raises ValueError
    for empty or otherwise malformed input.
    """
    if not isinstance(text, str):
        raise ValueError(f"expected a string, got {type(text).__name__}")
    match = _PATTERN.fullmatch(text)
    if not text or match is None:
        raise ValueError(f"invalid duration: {text!r}")
    hours, minutes, secs = (int(g) if g is not None else 0 for g in match.groups())
    return hours * 3600 + minutes * 60 + secs

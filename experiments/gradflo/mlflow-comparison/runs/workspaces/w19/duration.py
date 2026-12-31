import re

_PATTERN = re.compile(r"(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?")


def seconds(text):
    """Return the number of seconds in a duration string such as "1h30m", "45s" or "2h5m10s".

    Components must appear in h, m, s order, each at most once, and at least one must be present.
    Raises ValueError for any other text.
    """
    if not isinstance(text, str):
        raise ValueError(f"invalid duration: {text!r}")
    match = _PATTERN.fullmatch(text)
    if not match or not text:
        raise ValueError(f"invalid duration: {text!r}")
    hours, minutes, secs = (int(g) if g is not None else 0 for g in match.groups())
    if match.group(1) is None and match.group(2) is None and match.group(3) is None:
        raise ValueError(f"invalid duration: {text!r}")
    return hours * 3600 + minutes * 60 + secs

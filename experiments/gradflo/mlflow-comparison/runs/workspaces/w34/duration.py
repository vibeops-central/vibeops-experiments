import re

_DURATION_RE = re.compile(
    r"(?:(?P<h>[0-9]+)h)?(?:(?P<m>[0-9]+)m)?(?:(?P<s>[0-9]+)s)?"
)


def seconds(text):
    """Return the number of seconds in a duration such as "1h30m", "45s" or "2h5m10s".

    Units must appear in the order h, m, s; each is optional but at least one is required.
    Raises ValueError for any other text.
    """
    if not isinstance(text, str):
        raise ValueError(f"invalid duration: {text!r}")
    match = _DURATION_RE.fullmatch(text)
    if not match or not text:
        raise ValueError(f"invalid duration: {text!r}")
    hours = int(match.group("h") or 0)
    minutes = int(match.group("m") or 0)
    secs = int(match.group("s") or 0)
    return hours * 3600 + minutes * 60 + secs

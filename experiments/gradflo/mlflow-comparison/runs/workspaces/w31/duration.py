import re

_DURATION_RE = re.compile(
    r"(?:([0-9]+)h)?(?:([0-9]+)m)?(?:([0-9]+)s)?"
)


def seconds(text):
    """Return the number of seconds in a duration string such as "1h30m", "45s" or "2h5m10s".

    Components must appear in the order h, m, s, each at most once, and at least
    one component must be present. Any other text raises ValueError.
    """
    if not isinstance(text, str):
        raise ValueError(f"expected a string, got {type(text).__name__}")

    match = _DURATION_RE.fullmatch(text)
    if not match or not text:
        raise ValueError(f"invalid duration: {text!r}")

    hours, minutes, secs = (int(g) if g is not None else 0 for g in match.groups())
    return hours * 3600 + minutes * 60 + secs

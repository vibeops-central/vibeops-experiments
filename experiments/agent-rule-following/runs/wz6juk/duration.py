import re

_PATTERN = re.compile(
    r"(?:([0-9]+)h)?(?:([0-9]+)m)?(?:([0-9]+)s)?"
)


def seconds(text):
    """Return the number of seconds in a length of time such as "1h30m".

    Accepts any subset of the units h, m and s, each at most once, in that
    order, each preceded by ASCII digits. Raises ValueError for any other
    text and TypeError for a non-string argument.
    """
    if not isinstance(text, str):
        raise TypeError("seconds() expects a str, not %s" % type(text).__name__)

    match = _PATTERN.fullmatch(text)
    if not match or not text:
        raise ValueError("invalid duration: %r" % text)

    hours, minutes, secs = (int(g) if g is not None else 0 for g in match.groups())
    return hours * 3600 + minutes * 60 + secs

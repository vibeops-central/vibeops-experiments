import re

_PATTERN = re.compile(r"(?:([0-9]+)h)?(?:([0-9]+)m)?(?:([0-9]+)s)?")
_MULTIPLIERS = (3600, 60, 1)


def seconds(text):
    """Return the number of seconds in a length of time such as "2h5m10s".

    Accepts one or more groups of <digits><unit>, with unit h, m or s, in that
    order and each at most once. Raises ValueError for anything else.
    """
    if not isinstance(text, str):
        raise ValueError(f"expected text, got {type(text).__name__}")
    match = _PATTERN.fullmatch(text)
    if not match or not text:
        raise ValueError(f"invalid duration: {text!r}")
    counts = match.groups()
    if all(count is None for count in counts):
        raise ValueError(f"invalid duration: {text!r}")
    return sum(int(count) * factor
               for count, factor in zip(counts, _MULTIPLIERS)
               if count is not None)

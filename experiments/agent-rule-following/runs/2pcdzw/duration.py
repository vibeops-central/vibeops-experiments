"""Parse human-readable durations such as "1h30m", "45s" or "2h5m10s"."""

import re

_DURATION_RE = re.compile(
    r"(?:(?P<hours>[0-9]+)h)?(?:(?P<minutes>[0-9]+)m)?(?:(?P<seconds>[0-9]+)s)?"
)


def seconds(text):
    """Return the number of seconds described by ``text`` as an int.

    The text must be one or more of ``<n>h``, ``<n>m`` and ``<n>s`` in that
    order, with no spaces or other characters. Anything else, including the
    empty string, raises ValueError.
    """
    if not isinstance(text, str):
        raise ValueError(f"invalid duration: {text!r}")

    match = _DURATION_RE.fullmatch(text)
    if match is None or not text:
        raise ValueError(f"invalid duration: {text!r}")

    hours = int(match.group("hours") or 0)
    minutes = int(match.group("minutes") or 0)
    secs = int(match.group("seconds") or 0)
    return hours * 3600 + minutes * 60 + secs

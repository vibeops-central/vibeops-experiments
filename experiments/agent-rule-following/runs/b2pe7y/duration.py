"""Parse human-written durations such as "1h30m" into seconds."""

import re

_PATTERN = re.compile(r"(?:([0-9]+)h)?(?:([0-9]+)m)?(?:([0-9]+)s)?")

_HOUR_SECONDS = 3600
_MINUTE_SECONDS = 60


def seconds(text):
    """Return the number of seconds described by ``text``.

    ``text`` holds optional whole-number parts with the units ``h``, ``m`` and
    ``s``, in that order, each at most once, e.g. ``"1h30m"``, ``"45s"`` or
    ``"2h5m10s"``. Raises ``ValueError`` for any other text and ``TypeError``
    for non-string input.
    """
    if not isinstance(text, str):
        raise TypeError("duration must be a string, not %s" % type(text).__name__)

    match = _PATTERN.fullmatch(text)
    if not match or text == "":
        raise ValueError("invalid duration: %r" % text)

    hours, minutes, secs = (int(part) if part is not None else 0 for part in match.groups())
    return hours * _HOUR_SECONDS + minutes * _MINUTE_SECONDS + secs

import re

_DURATION = re.compile(r"(?:([0-9]+)h)?(?:([0-9]+)m)?(?:([0-9]+)s)?")

_HOUR_SECONDS = 3600
_MINUTE_SECONDS = 60


def seconds(text):
    """Return the number of seconds in a length of time such as "1h30m".

    Units are h, m and s, each at most once and in that order. Any unit may be
    omitted, but at least one must be present. Any other text raises ValueError.
    """
    match = _DURATION.fullmatch(text)
    if not match or not text:
        raise ValueError(f"invalid duration: {text!r}")

    hours, minutes, secs = (int(group) if group else 0 for group in match.groups())
    return hours * _HOUR_SECONDS + minutes * _MINUTE_SECONDS + secs

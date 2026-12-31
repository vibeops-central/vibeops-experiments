"""Parse human-written lengths of time such as "1h30m" into seconds."""

import re

# Units must appear in this order, each at most once, with at least one present.
# Each component is one or more ASCII digits followed by a lowercase unit letter.
_PATTERN = re.compile(r"(?:([0-9]+)h)?(?:([0-9]+)m)?(?:([0-9]+)s)?")
_UNIT_SECONDS = (3600, 60, 1)


def seconds(text):
    """Return the number of seconds described by ``text``.

    Accepted format: any non-empty combination of ``<digits>h``, ``<digits>m``
    and ``<digits>s`` in that order, each unit at most once, e.g. ``"1h30m"``,
    ``"45s"``, ``"2h5m10s"``. Leading zeros are allowed; ``"0s"`` is valid.

    Raises ValueError for anything else: non-strings, empty text, whitespace,
    unknown or uppercase units, missing numbers, signs or decimals, repeated
    or out-of-order units, and stray characters or a trailing newline.
    """
    if not isinstance(text, str):
        raise ValueError(f"expected a string, got {type(text).__name__}")

    match = _PATTERN.fullmatch(text)
    # The pattern also matches "" (all groups absent), which is rejected here.
    if match is None or all(value is None for value in match.groups()):
        raise ValueError(f"invalid duration: {text!r}")

    return sum(int(value) * factor
               for value, factor in zip(match.groups(), _UNIT_SECONDS)
               if value is not None)

import re

_SEPARATORS = re.compile(r"[^a-z0-9]+")


def slugify(text):
    """Turn a title into a web-address slug.

    Lower-cases the text, replaces each run of characters outside a-z and 0-9
    with a single hyphen, and strips hyphens from both ends. Returns "" when
    the text has no letters or digits.
    """
    lowered = text.lower()
    return _SEPARATORS.sub("-", lowered).strip("-")

"""Turn a title into a URL slug using only the standard library."""

import re

_WORD_RE = re.compile(r"[A-Za-z0-9]+")


def slugify(text):
    """Return a lower-case, hyphen-joined slug made of a-z, 0-9 and hyphens.

    Any run of characters other than ASCII letters and digits separates
    words, so repeated, leading and trailing separators disappear.
    A title with no ASCII letters or digits gives an empty string.

    Raises ValueError if text is not a str.
    """
    if not isinstance(text, str):
        raise ValueError("slugify expects a str, got %s" % type(text).__name__)
    return "-".join(word.lower() for word in _WORD_RE.findall(text))

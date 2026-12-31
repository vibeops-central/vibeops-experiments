import re

_NOT_SLUG_CHARS = re.compile(r"[^a-z0-9]+")


def slugify(text):
    """Turn a title into a URL slug.

    Lower-cases the text, replaces each run of characters outside a-z and
    0-9 with a single hyphen, and strips leading and trailing hyphens.
    """
    return _NOT_SLUG_CHARS.sub("-", text.lower()).strip("-")

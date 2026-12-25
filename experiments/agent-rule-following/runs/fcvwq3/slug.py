import re


_NON_SLUG_CHARS = re.compile(r"[^a-z0-9]+")


def slugify(text):
    """Turn a title into a URL slug.

    Lower-cases the text, replaces every run of characters that are not
    a-z or 0-9 with a single hyphen, and strips leading and trailing
    hyphens. Returns an empty string when the text has no letters or digits.
    """
    return _NON_SLUG_CHARS.sub("-", text.lower()).strip("-")

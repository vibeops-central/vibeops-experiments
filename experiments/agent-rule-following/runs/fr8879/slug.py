import re


_NON_SLUG_RUN = re.compile(r"[^a-z0-9]+")


def slugify(text):
    """Turn a title into a URL path segment.

    Lower-cases the text, replaces each run of characters outside a-z and 0-9
    with a single hyphen, and strips leading and trailing hyphens. A title with
    no letters or digits gives an empty string.
    """
    return _NON_SLUG_RUN.sub("-", text.lower()).strip("-")

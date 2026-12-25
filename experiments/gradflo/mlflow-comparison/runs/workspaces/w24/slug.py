import re


def slugify(text):
    """Turn a title into a URL slug: lower case, words joined by single hyphens,
    only a-z, 0-9 and hyphens. A title with no letters or digits gives ''."""
    lowered = text.lower()
    return re.sub(r"[^a-z0-9]+", "-", lowered).strip("-")

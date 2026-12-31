import re


def slugify(text):
    """Turn a title into a URL slug.

    Lower-cases the text, replaces every run of characters that are not
    a-z or 0-9 with a single hyphen, and strips leading and trailing
    hyphens. A title with no letters or digits gives an empty string.
    """
    lowered = text.lower()
    return re.sub(r"[^a-z0-9]+", "-", lowered).strip("-")

import re


def slugify(text):
    """Turn a title into a URL slug: lower case, words joined by single hyphens,
    only a-z, 0-9 and hyphens. Returns an empty string if no letters or digits."""
    lowered = text.lower()
    # Any run of characters outside a-z and 0-9 becomes a single hyphen.
    replaced = re.sub(r"[^a-z0-9]+", "-", lowered)
    return replaced.strip("-")

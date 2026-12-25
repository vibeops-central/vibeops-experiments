import re


def slugify(text):
    """Turn a title into a URL slug.

    Lower case, words joined by single hyphens, only a-z, 0-9 and hyphens.
    A title with no ASCII letters or digits gives an empty string.
    """
    # Replace every run of non-ASCII-alphanumeric characters with one hyphen
    # before lower-casing, so Unicode case mappings cannot introduce stray
    # characters into the slug.
    parts = re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-")
    return parts.lower()

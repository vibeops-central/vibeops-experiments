import re
import unicodedata


def slugify(text):
    """Turn a title into a URL slug: lower case, words joined by single hyphens,
    only a-z, 0-9 and hyphens. Returns "" if there are no letters or digits."""
    # Decompose accented characters and drop the accents so "Café" becomes "cafe".
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    lowered = ascii_text.lower()
    # Any run of characters outside a-z and 0-9 becomes a single hyphen.
    hyphenated = re.sub(r"[^a-z0-9]+", "-", lowered)
    return hyphenated.strip("-")

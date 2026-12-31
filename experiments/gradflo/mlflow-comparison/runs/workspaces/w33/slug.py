import re
import unicodedata


def slugify(text):
    """Turn a title into a URL slug: lower case, words joined by single hyphens,
    only a-z, 0-9 and hyphens. Returns "" if there are no letters or digits."""
    # Decompose accented characters and drop the accents (e.g. "Café" -> "Cafe").
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    # Any run of characters outside a-z and 0-9 becomes a single hyphen.
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text.lower())
    return slug.strip("-")

import re
import unicodedata


def slugify(text):
    """Turn a title into a URL slug: lower case, words joined by single hyphens,
    only a-z, 0-9 and hyphens. Accents are dropped (e.g. "Café" -> "cafe").
    Returns an empty string if the title has no letters or digits."""
    normalized = unicodedata.normalize("NFKD", text)
    ascii_only = normalized.encode("ascii", "ignore").decode("ascii")
    lowered = ascii_only.lower()
    words = re.findall(r"[a-z0-9]+", lowered)
    return "-".join(words)

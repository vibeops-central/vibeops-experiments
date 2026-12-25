import re
import unicodedata


def slugify(text):
    """Turn a title into a URL slug.

    Lower case, words joined by single hyphens, only a-z, 0-9 and hyphens.
    Accented letters are reduced to their base letter (e.g. "café" -> "cafe").
    Returns an empty string when the title has no letters or digits.
    """
    normalized = unicodedata.normalize("NFKD", str(text))
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    lowered = ascii_text.lower()
    return re.sub(r"[^a-z0-9]+", "-", lowered).strip("-")

import re
import unicodedata


def slugify(text):
    """Turn a title into a URL slug.

    Lower-cases the text, strips accents (so "Café" becomes "cafe"), keeps
    only a-z and 0-9, and joins the remaining words with single hyphens.
    Returns an empty string when the title has no letters or digits.
    """
    normalized = unicodedata.normalize("NFKD", text.lower())
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")

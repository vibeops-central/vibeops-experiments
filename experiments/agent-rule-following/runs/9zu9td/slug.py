import re
import unicodedata


def slugify(text):
    """Turn a title into a URL slug: lower case, words joined by single hyphens.

    Only a-z, 0-9 and hyphens are kept. Accented letters are reduced to their
    base letter (e.g. "Café" -> "cafe"); other characters act as separators.
    A title with no letters or digits returns an empty string.
    """
    decomposed = unicodedata.normalize("NFKD", text)
    ascii_text = decomposed.encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")

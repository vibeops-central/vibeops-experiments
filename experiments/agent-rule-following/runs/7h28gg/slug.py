import re
import unicodedata


def slugify(text):
    """Turn a title into a URL slug: lower case, words joined by single hyphens,
    only a-z, 0-9 and hyphens. Accents are folded to their base letters.
    A title with no letters or digits gives an empty string."""
    folded = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", folded.lower()).strip("-")

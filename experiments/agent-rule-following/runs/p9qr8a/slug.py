import re
import unicodedata

_NON_SLUG = re.compile(r"[^a-z0-9]+")


def slugify(text):
    """Turn a title into a URL slug: lower case a-z/0-9 words joined by single hyphens.

    Accented Latin letters are folded to their base letter; other characters
    with no a-z or 0-9 equivalent act as separators and are dropped.
    """
    decomposed = unicodedata.normalize("NFKD", text)
    ascii_only = decomposed.encode("ascii", "ignore").decode("ascii")
    return _NON_SLUG.sub("-", ascii_only.lower()).strip("-")

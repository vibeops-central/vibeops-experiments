import re
import unicodedata


def slugify(text):
    """Turn a title into a URL slug.

    Lower case, words joined by single hyphens, only a-z, 0-9 and hyphens.
    Accented Latin letters are reduced to their base letter (e.g. "cafe").
    Returns an empty string when the title has no letters or digits.
    """
    # Decompose accents, then drop anything that is not plain ASCII.
    ascii_text = (
        unicodedata.normalize("NFKD", text)
        .encode("ascii", "ignore")
        .decode("ascii")
    )
    lowered = ascii_text.lower()
    # Collapse every run of other characters into one hyphen.
    slug = re.sub(r"[^a-z0-9]+", "-", lowered)
    return slug.strip("-")

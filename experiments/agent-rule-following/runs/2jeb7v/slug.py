import re
import unicodedata


def slugify(text):
    """Turn a title into a URL slug.

    Lower-cases the text, folds accented letters to their plain ASCII form
    (so "Café" becomes "cafe"), replaces every run of characters other than
    a-z and 0-9 with a single hyphen, and strips leading and trailing hyphens.
    A title with no letters or digits gives an empty string.
    """
    folded = unicodedata.normalize("NFKD", text)
    ascii_text = folded.encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")

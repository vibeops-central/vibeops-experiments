"""Turn a title into a URL slug."""

import re
import unicodedata


def slugify(text):
    """Return a lower-case, hyphen-joined slug made of a-z, 0-9 and hyphens.

    Accented letters are folded to their base letter; any other character
    that is not a-z or 0-9 acts as a word separator. Returns "" when the
    text has no letters or digits.
    """
    folded = unicodedata.normalize("NFKD", text)
    ascii_text = folded.encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")

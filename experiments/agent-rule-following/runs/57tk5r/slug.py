"""Turn a title into a URL slug."""

import re
import unicodedata

_NON_SLUG_RUN = re.compile(r"[^a-z0-9]+")


def slugify(text):
    """Return the URL slug for ``text``.

    Lower case, words joined by single hyphens, only ``a``-``z``, ``0``-``9``
    and ``-``. Accented letters keep their base letter; other characters that
    are not ``a``-``z`` or ``0``-``9`` act as word separators. A title with no
    letters or digits gives an empty string.
    """
    decomposed = unicodedata.normalize("NFKD", text)
    base = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return _NON_SLUG_RUN.sub("-", base.lower()).strip("-")

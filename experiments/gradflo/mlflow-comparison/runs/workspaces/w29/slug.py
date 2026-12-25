"""Turn a title into the part of a web address that names a page."""

import re
import unicodedata

_NON_SLUG_RUN = re.compile(r"[^a-z0-9]+")


def slugify(text):
    """Return the URL slug for ``text``.

    The result is lower case, words are joined by single hyphens, and it
    contains only a-z, 0-9 and hyphens.

    Edge cases:
    - Accented Latin letters fold to their base letter ("Cafe" from "Café").
    - Any other character outside a-z and 0-9 (spaces, punctuation,
      hyphens, underscores, non-Latin scripts) acts as a word separator.
      A run of separators becomes one hyphen.
    - Leading and trailing separators are dropped.
    - A title with no a-z or 0-9 characters, including the empty string,
      gives "".

    Raises ValueError if ``text`` is not a str.
    """
    if not isinstance(text, str):
        raise ValueError(
            f"slugify expects a str, not {type(text).__name__}"
        )
    decomposed = unicodedata.normalize("NFKD", text)
    base_letters = "".join(
        ch for ch in decomposed if unicodedata.category(ch) != "Mn"
    )
    return _NON_SLUG_RUN.sub("-", base_letters.lower()).strip("-")

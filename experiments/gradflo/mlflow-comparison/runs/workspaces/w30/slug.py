"""Turn a title into a URL slug: lower case, words joined by single hyphens,
only the characters a-z, 0-9 and hyphen."""

import re
import unicodedata

_APOSTROPHES = re.compile(r"['\u2019]")
_NON_SLUG = re.compile(r"[^a-z0-9]+")


def slugify(text):
    """Return the URL slug for ``text``.

    Examples:
        slugify("Hello World") -> "hello-world"
        slugify("  Don't  stop -- now!  ") -> "dont-stop-now"
        slugify("!!!") -> ""

    Raises ValueError if ``text`` is not a str.
    """
    if not isinstance(text, str):
        raise ValueError("slugify expects a str, got %s" % type(text).__name__)

    # Fold accents to their ASCII base letter; characters with no ASCII form
    # are dropped by the encode step.
    folded = unicodedata.normalize("NFKD", text)
    ascii_text = folded.encode("ascii", "ignore").decode("ascii")

    # Apostrophes are removed rather than split on, so "Don't" -> "dont".
    ascii_text = _APOSTROPHES.sub("", ascii_text).lower()

    # Any run of other characters (spaces, punctuation, underscores, existing
    # hyphens) becomes one hyphen; leading and trailing hyphens are removed.
    return _NON_SLUG.sub("-", ascii_text).strip("-")

"""Turn a title into a URL slug: lower case, words joined by single hyphens,
only the characters a-z, 0-9 and hyphen.

Edge cases handled:
- non-string input (None, bytes, numbers, ...) raises ValueError
- empty string or no letters/digits gives ""
- runs of separators (spaces, punctuation, underscores, other characters)
  collapse into one hyphen
- leading and trailing separators are removed
- characters outside a-z and 0-9 (for example accented letters) are treated
  as separators
"""

import re

_RUN_OF_NON_SLUG = re.compile(r"[^a-z0-9]+")


def slugify(text):
    if not isinstance(text, str):
        raise ValueError(
            f"slugify expects a str, got {type(text).__name__}"
        )
    lowered = text.lower()
    return _RUN_OF_NON_SLUG.sub("-", lowered).strip("-")

"""Small statistics helpers."""

import math

_REAL_TYPES = (int, float)


def mean(values):
    return sum(values) / len(values)


def _checked_numbers(values):
    """Return values as a list, raising ValueError for input that is not a usable sample."""
    try:
        items = list(values)
    except TypeError:
        raise ValueError("median needs a sequence of numbers")
    if not items:
        raise ValueError("median of an empty sequence is undefined")
    for x in items:
        if isinstance(x, bool) or not isinstance(x, _REAL_TYPES):
            raise ValueError(f"median needs real numbers, got {x!r}")
        if isinstance(x, float) and math.isnan(x):
            raise ValueError("median does not accept NaN")
    return items


def median(values):
    """Return the median of a non-empty sequence of real numbers.

    The input is not modified. For an even number of values the result is
    the mean of the two middle values. Raises ValueError for empty input,
    non-numeric items, booleans, or NaN.
    """
    items = sorted(_checked_numbers(values))
    n = len(items)
    mid = n // 2
    if n % 2:
        return items[mid]
    return (items[mid - 1] + items[mid]) / 2

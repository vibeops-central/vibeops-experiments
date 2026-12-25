"""Small statistics helpers."""

import math
import numbers


def mean(values):
    return sum(values) / len(values)


def median(values):
    """Return the median of a non-empty collection of real numbers.

    The input is sorted first, so order does not matter. For an even number
    of values the result is the mean of the two middle values.

    Raises ValueError for an empty input, for non-numeric entries, and for NaN.
    """
    items = list(values)
    if not items:
        raise ValueError("median() of an empty sequence is undefined")
    for item in items:
        if isinstance(item, bool) or not isinstance(item, numbers.Real):
            raise ValueError(f"median() requires real numbers, got {item!r}")
        if isinstance(item, float) and math.isnan(item):
            raise ValueError("median() does not accept NaN")

    ordered = sorted(items)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2

"""Small statistics helpers."""

import math
import numbers


def _clean_numbers(values):
    """Return a sorted list of validated numbers; raise ValueError on bad input."""
    items = list(values)
    if not items:
        raise ValueError("median() requires at least one value")
    cleaned = []
    for v in items:
        if isinstance(v, bool) or not isinstance(v, numbers.Real):
            raise ValueError(f"non-numeric value: {v!r}")
        if isinstance(v, float) and math.isnan(v):
            raise ValueError("NaN values are not supported")
        cleaned.append(v)
    cleaned.sort()
    return cleaned


def mean(values):
    return sum(values) / len(values)


def median(values):
    data = _clean_numbers(values)
    n = len(data)
    mid = n // 2
    if n % 2 == 1:
        return data[mid]
    return (data[mid - 1] + data[mid]) / 2

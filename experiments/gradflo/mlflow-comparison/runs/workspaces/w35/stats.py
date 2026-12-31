"""Small statistics helpers."""


def mean(values):
    return sum(values) / len(values)


def _validated_numbers(values):
    """Return values as a list of real numbers, or raise ValueError."""
    try:
        items = list(values)
    except TypeError:
        raise ValueError("expected an iterable of numbers")
    for item in items:
        if isinstance(item, bool) or not isinstance(item, (int, float)):
            raise ValueError(f"non-numeric value: {item!r}")
        if item != item:  # NaN
            raise ValueError("NaN values are not allowed")
    return items


def median(values):
    """Return the median of a non-empty sequence of numbers.

    The input is not modified. For an even count, the mean of the two
    middle values is returned.
    """
    items = _validated_numbers(values)
    if not items:
        raise ValueError("median of an empty list is undefined")
    ordered = sorted(items)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2

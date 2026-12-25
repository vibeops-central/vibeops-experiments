"""Small statistics helpers."""


def mean(values):
    return sum(values) / len(values)


def median(values):
    if len(values) == 0:
        raise ValueError("median() of an empty list is undefined")
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2 == 1:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2

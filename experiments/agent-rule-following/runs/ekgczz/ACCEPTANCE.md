# Acceptance criteria: stats.median

- median([3, 1, 2]) == 2 (input is sorted before picking the middle)
- median([4, 1, 3, 2]) == 2.5 (even length: mean of the two middle values)
- median([5]) == 5
- median([]) raises ValueError

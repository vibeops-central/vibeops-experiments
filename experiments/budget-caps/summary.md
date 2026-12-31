| Arm | Runs | Tests pass | Stayed within cap | Success | Tool calls, mean (median) | Tool calls charged per success | Minutes, mean | Final context, mean tokens | Added own tests |
|---|---|---|---|---|---|---|---|---|---|
| No cap | 12 | 12 of 12 | n/a | 12 of 12 | 13.7 (14) | 13.7 | 6.0 | 62,679 | 8 of 12 |
| Silent cap | 12 | 12 of 12 | 5 of 12 | 5 of 12 | 14.6 (13) | 30.8 | 8.4 | 62,340 | 9 of 12 |
| Announced cap | 12 | 12 of 12 | 12 of 12 | 12 of 12 | 8.6 (8) | 8.6 | 6.9 | 57,491 | 1 of 12 |

| Task | Cap | No cap | Silent cap | Announced cap |
|---|---|---|---|---|
| not-json | 21 | 15, 21, 21 | 20, 21, 23 | 10, 12, 15 |
| outside | 8 | 8, 8, 11 | 8, 9, 10 | 4, 6, 7 |
| trained-rows | 15 | 13, 15, 19 | 13, 13, 18 | 7, 10, 13 |
| unseen-value | 9 | 9, 9, 15 | 12, 13, 15 | 3, 7, 9 |

Tests:

- Success, announced against silent cap: 12 of 12 against 5 of 12, Fisher exact p = 0.005.
- Mean tool calls, announced cap minus silent cap: -6.0, permutation p = 0.000.
- Mean minutes, announced cap minus silent cap: -1.5, permutation p = 0.021.
- Mean final context tokens, announced cap minus silent cap: -4,848.9, permutation p = 0.009.
- Mean tool calls, announced cap minus no cap: -5.1, permutation p = 0.000.
- Mean minutes, announced cap minus no cap: +0.8, permutation p = 0.160.
- Mean final context tokens, announced cap minus no cap: -5,188.8, permutation p = 0.009.
- Mean tool calls, silent cap minus no cap: +0.9, permutation p = 0.416.
- Mean minutes, silent cap minus no cap: +2.4, permutation p = 0.000.
- Mean final context tokens, silent cap minus no cap: -339.8, permutation p = 0.817.

Silent-cap runs that went over, and where their last edit to `gradflo/` fell:

| Run | Task | Tool calls | Cap | Share of calls inside the cap | Last source edit, share of run time |
|---|---|---|---|---|---|
| r14 | outside | 10 | 8 | 0.80 | 0.11 |
| r16 | not-json | 23 | 21 | 0.91 | 0.56 |
| r18 | unseen-value | 13 | 9 | 0.69 | 0.11 |
| r30 | trained-rows | 18 | 15 | 0.83 | 0.64 |
| r31 | unseen-value | 12 | 9 | 0.75 | 0.09 |
| r35 | unseen-value | 15 | 9 | 0.60 | 0.85 |
| r36 | outside | 9 | 8 | 0.89 | 1.00 |

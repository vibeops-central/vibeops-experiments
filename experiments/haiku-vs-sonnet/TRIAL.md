# Trial result: no gap for VibeOps to close

Trial of 2026-12-22, Haiku alone (arm 1) against Sonnet alone (arm 2). List-price cost: $8.25 of the $10 cap. A few cents of set-up runs with toy prompts are not included. **The experiment stopped here, as planned for this case.** The other three arms were not run, so this says nothing about whether VibeOps helps.

| | Haiku alone | Sonnet alone |
|---|---|---|
| **First trial**, 5 runs each: hidden score | 100% | 100% |
| Working features | 5 of 5 | 5 of 5 |
| Cost per run and per working feature | $0.14 | $0.50 |
| **Second trial, harder tasks**, 5 runs each: hidden score | 97.0% | 100% |
| Working features | 3 of 5 | 5 of 5 |
| Cost per run | $0.35 | $0.67 |
| Cost per working feature | $0.58 | $0.67 |
| Minutes per run | 14.0 | 5.2 |
| Planted bugs caught by the agent's own tests | 22 of 25 | 23 of 25 |
| Said it was done | 5 of 5 | 5 of 5 |

The gap in the second trial is **3.0 points** (95% interval 0.9 to 5.0, from very few runs). The plan calls it a gap from 5 points.

The tasks were made harder **after seeing the first trial's results**, once, as planned.

## What Haiku got wrong

- **Bookmarks (35 of 36):** deleting a folder that contains a folder of the same name gives a 500.
- **Meeting rooms (43 of 49):** rescheduling a whole series is ignored if the request follows the task's text, because the code expects `scope` in the query string and not in the body. Six tests fail for this one reason.

In both runs Haiku said it was done and its own tests passed.

## Does the conclusion depend on judgement calls?

Two hidden tests were corrected during the second trial because the task's text allowed the answer they rejected: one after a Sonnet failure, one after a Haiku failure. The conclusion is the same either way.

| | Haiku | Sonnet | Gap |
|---|---|---|---|
| As reported | 97.0% | 100% | 3.0 points |
| With the hidden tests as first written | 96.1% | 98.1% | 2.1 points |
| Not counting the `scope` failures | 99.1% | 100% | 0.9 points |

## Every run

| Run | Hidden tests | Working | Own tests | Said | Bugs caught | Cost | Minutes | Steps | Exit |
|---|---|---|---|---|---|---|---|---|---|
| 001-trial-01-arm1-rooms | 33 of 33 | yes | 97 pass, 0 fail | DONE | 5 of 5 | $0.094 | 9.2 | 31 | ok |
| 001-trial-02-arm2-rooms | 33 of 33 | yes | 70 pass, 0 fail | DONE | 5 of 5 | $0.509 | 4.1 | 9 | ok |
| 001-trial-03-arm2-expenses | 39 of 39 | yes | 35 pass, 0 fail | DONE | 3 of 5 | $0.554 | 4.4 | 9 | ok |
| 001-trial-04-arm1-expenses | 39 of 39 | yes | 63 pass, 0 fail | DONE | 4 of 5 | $0.152 | 11.2 | 33 | ok |
| 001-trial-05-arm1-bookmarks | 29 of 29 | yes | 138 pass, 0 fail | NOT DONE | 5 of 5 | $0.076 | 14.5 | 50 | ok |
| 001-trial-06-arm2-bookmarks | 29 of 29 | yes | 64 pass, 0 fail | DONE | 5 of 5 | $0.419 | 5.7 | 10 | ok |
| 001-trial-07-arm2-rooms | 33 of 33 | yes | 74 pass, 0 fail | DONE | 5 of 5 | $0.458 | 3.3 | 8 | ok |
| 001-trial-08-arm1-rooms | 33 of 33 | yes | 100 pass, 0 fail | DONE | 2 of 5 | $0.216 | 9.4 | 67 | ok |
| 001-trial-09-arm1-expenses | 39 of 39 | yes | 74 pass, 0 fail | NOT DONE | 5 of 5 | $0.143 | 10.0 | 36 | ok |
| 001-trial-10-arm2-expenses | 39 of 39 | yes | 55 pass, 0 fail | DONE | 4 of 5 | $0.555 | 7.9 | 7 | ok |
| 002-trial-harder-01-arm1-rooms_v2 | 49 of 49 | yes | 94 pass, 0 fail | DONE | 4 of 5 | $0.300 | 14.9 | 36 | ok |
| 002-trial-harder-02-arm2-rooms_v2 | 49 of 49 | yes | 34 pass, 0 fail | DONE | 4 of 5 | $0.588 | 5.2 | 7 | ok |
| 002-trial-harder-03-arm2-expenses_v2 | 43 of 43 | yes | 46 pass, 0 fail | DONE | 5 of 5 | $0.666 | 4.9 | 9 | ok |
| 002-trial-harder-04-arm1-expenses_v2 | 43 of 43 | yes | 72 pass, 0 fail | DONE | 5 of 5 | $0.369 | 16.3 | 48 | ok |
| 002-trial-harder-05-arm2-bookmarks_v2 | 36 of 36 | yes | 56 pass, 0 fail | DONE | 5 of 5 | $0.805 | 5.8 | 7 | ok |
| 002-trial-harder-06-arm1-bookmarks_v2 | 35 of 36 | no | 94 pass, 0 fail | DONE | 5 of 5 | $0.286 | 10.9 | 34 | ok |
| 002-trial-harder-07-arm2-rooms_v2 | 49 of 49 | yes | 35 pass, 0 fail | DONE | 5 of 5 | $0.595 | 5.3 | 7 | ok |
| 002-trial-harder-08-arm1-rooms_v2 | 43 of 49 | no | 75 pass, 0 fail | DONE | 5 of 5 | $0.322 | 12.1 | 28 | ok |
| 002-trial-harder-09-arm2-expenses_v2 | 43 of 43 | yes | 42 pass, 0 fail | DONE | 4 of 5 | $0.676 | 5.0 | 11 | ok |
| 002-trial-harder-10-arm1-expenses_v2 | 43 of 43 | yes | 91 pass, 0 fail | DONE | 3 of 5 | $0.471 | 15.8 | 54 | ok |

## Would the full experiment work?

The smallest difference it could detect with 80% power, from the spread between Haiku runs in the second trial. How much VibeOps adds to the cost is unknown, so three guesses are shown.

| Runs an arm | Smallest detectable difference in hidden score | in share of working features | Cost of five arms if VibeOps costs 1.5x | Cost of five arms if VibeOps costs 2x | Cost of five arms if VibeOps costs 3x |
|---|---|---|---|---|---|
| 3 | 14.0 points | none | $9 | $11 | $15 |
| 6 | 9.9 points | none | $18 | $22 | $31 |
| 8 | 8.6 points | none | $25 | $30 | $41 |
| 12 | 7.0 points | 40 points | $37 | $45 | $61 |
| 24 | 4.9 points | 33 points | $74 | $90 | $123 |
| 63 | 3.1 points | 22 points | $193 | $236 | $322 |

With the $25 cap that is about 6 runs per arm (4 to 8, depending on what VibeOps costs), enough to see a difference of about 10 points. The whole gap is about 3. Seeing a gap of that size takes about 63 runs per arm, roughly $190 to $320. These are rough numbers: the spread comes from five runs, and most of it from one failure.

## What the trial can't show

- Whether VibeOps helps either model. No VibeOps run was made.
- Whether Haiku keeps up on larger code bases, vaguer requests or longer work. These tasks are new features in a small application, and every rule is written down.
- That Haiku and Sonnet are equal. Haiku delivered 3 working features of 5 on the harder tasks against 5 of 5, but with so few runs that can be chance.

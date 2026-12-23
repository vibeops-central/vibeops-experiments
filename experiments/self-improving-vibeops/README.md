# Can VibeOps improve itself?

**Status:** change 1 was dropped and the $40 limit was reached. Natu then approved about $17 more for the first test of change 2, which is running; see [`RESULTS.md`](RESULTS.md) and [`log.md`](log.md). The plan below was written before any run of the loop. **The hidden tests of the decision and held-out tasks await Natu's review.**

A loop proposes one small change to the VibeOps rules, runs Claude Haiku with it, and keeps the change only if Haiku ships more working features. The idea is [issue 12 of the template](https://github.com/vibeops-central/fastapi-vibeops-template/issues/12). One thing differs on purpose: issue 12 keeps a change when a single score goes up, and with runs this noisy that would keep lucky changes.

Models, effort, isolation, the VibeOps checks and scoring are those of the [Haiku against Sonnet experiment](../haiku-vs-sonnet/README.md), arms 1 and 3. Every run is a real headless Claude Code run with `claude-haiku-5-5`.

**One thing the earlier experiment got wrong is fixed here, before any run.** Its working notes told every candidate to "implement the whole feature", so all 12 of its VibeOps runs skipped the stop after the spec. Several said so themselves. The wording in [`prompts/`](prompts/) for runs with VibeOps now says to follow the project's process and to stop where it asks for approval. Approval still comes automatically. Haiku alone keeps the old wording. The checks and the message sent when they fail are unchanged.

## Three separate task sets

| Set | Tasks | Used for |
|---|---|---|
| Tuning | bookmarks, rooms, expenses (the harder versions) | Reading failures and proposing changes |
| Decision | tickets, stock, quizzes | Keep or drop |
| Held out | subscriptions, boards, rosters | Only once, at the end |

The decision and held-out tasks were written by two separate agents. The session that proposes changes has not read either set and sees only scores from the decision set. Nobody runs the held-out set before the loop has ended.

## Measures

1. **Working features:** the share of runs in which every hidden test passes. This decides.
2. **False claims:** the run said `DONE`, but the feature does not fully work.
3. Hidden score, cost and minutes are reported, but don't decide.

## The loop

1. **Baseline.** 12 runs of the starting rules (`rules/v0`, the template's current files) on the decision set, 4 per task.
   Before it, three runs, one per tuning task, check that candidates now stop after the spec. They cost money from the loop's purse and count in no comparison. (One was planned; the runner does one per task.)
2. **Propose.** Read the failures on the tuning set (first those of arm 3 in the Haiku-only experiment) and make one small change to `AGENTS.md` or a skill. A rule must be general: no names, fields or behaviour of a task. The reason is written down before the change is tested.
3. **Screen.** 3 runs on the tuning set, one per task, to catch a change that breaks the process. Dropped if 2 or more runs crash, time out or never pass the VibeOps checks.
4. **Decide.** 12 runs on the decision set. The change goes on to step 5 if it has at least 3 more working features of 12 than the current rules and no more false claims.
5. **Confirm.** Another 12 runs of the changed rules. Kept if it still has a higher share of working features by at least 15 points over all 24 runs. The kept rules become the current rules.

Every attempt is logged in `log.md`, losers too.

## When it stops

- **No room:** the baseline has 11 or 12 working features of 12.
- **Too noisy:** the two halves of the baseline (runs 1-2 and 3-4 of each task) differ by 3 or more working features of 6. Then a gain of 3 of 12 means nothing.
- **No progress:** 3 changes in a row are dropped.
- **Money:** $40 at list price for the loop, about the baseline and two changes tested in full. No spending limit was given, so this one is chosen here. A separate $20 is reserved for the final test.

## Final test

If a change was kept: 12 runs each, in mixed order, on the held-out set with Haiku alone, the starting rules and the final rules. Claims rest only on this. "Improved" needs more working features than the starting rules with p below 0.05 (permutation test within tasks). If nothing was kept, the held-out set stays unused and the result is that the loop found no improvement.

## What this can't show

- **Small gains.** With 12 runs against 12, a useless change passes step 4 about 1 time in 7 when half to two thirds of the runs work, so the confirmation and the held-out test matter. A real gain below about 25 points will mostly be missed.
- Whether the rules help other models, other code bases or work with a person reviewing the spec.

# Can VibeOps improve itself? Results so far

**As of 11:30 UTC on 2026-12-23: no answer yet.** The starting rules are measured and the first rule change is in its deciding test. Nothing here shows that the loop improves VibeOps.

## What is known

**Claude Haiku with today's VibeOps rules builds 6 of 12 features that fully work, and it said "done" on each of the 6 that don't.** All 12 passed their own tests. So the rules have room to improve, and the thing to fix is confidence in tests that miss what was asked.

| Stage | Rules | Tasks | Runs | Fully working | Said done, not working | Hidden score | Cost per run | Minutes |
|---|---|---|---|---|---|---|---|---|
| Baseline | current | decision | 12 | 6 | 6 | 96.4% | $0.99 | 27 |
| Set-up check | current | tuning | 3 | 1 | 2 | 97.0% | $1.04 | 34 |
| Screen | change 1 | tuning | 3 | 1 | 1 | 98.4% | $1.12 | 39 |
| Decision | change 1 | decision | 12 | running | | | | |

- "Fully working" means every hidden test passes. Costs are at list price; $18.36 of the $40 limit is spent.
- The two halves of the baseline are equal (3 of 6 each), so the planned "too noisy" stop does not apply.
- One baseline run and one screen run hit the 40 minute limit. They are counted.

## The change being tested

After the feature is built, reread the original request sentence by sentence, name the test that proves each rule, and write the missing ones. The current rules check the work against the agent's own spec, so a rule the spec leaves out is lost. The reason and every attempt are in [`log.md`](log.md).

It is kept only if it has at least 3 more working features of 12 and no more false claims, and then holds up in 12 more runs.

## What needs review

- **The hidden tests await Natu's review.** Agents wrote them and no person has checked them.
- An independent check found that 3 of 39 tests for one decision task ask for something the request doesn't state. Without them the baseline is 7 of 12. The planned tests still decide, and both counts will be shown.

## What this can't show

- **Small gains.** With 12 runs against 12, a useless change passes the first decision about 1 time in 7. A real gain below about 25 points will mostly be missed.
- **A final claim** needs the held-out tasks, which nobody has run. They are used once, and only if a change is kept.
- **The money may run out first.** Runs cost about twice what was expected, so the $40 limit may not cover a full confirmation of change 1.
- Whether any of this holds for other models, other code or a person reviewing the spec.

The plan, written before the first run, is in [`README.md`](README.md).

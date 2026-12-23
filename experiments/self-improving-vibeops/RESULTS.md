# Can VibeOps improve itself? Results

**The loop found no improvement.** It tested one rule change. Claude Haiku built 6 of 12 features that fully work, the same as with the current rules, so the change was dropped. The $40 limit then left too little to test a second change. One failed change doesn't show that a loop like this can't work.

| 12 runs each | Current rules | Change 1 |
|---|---|---|
| Fully working features | 6 | 6 |
| Said done but not working | 6 | 5 |
| Hidden score | 96.4% | 97.4% |
| Cost per run | $0.99 | $1.13 |
| Cost per working feature | $1.98 | $2.26 |
| Minutes per run | 27 | 32 |

"Fully working" means every hidden test passes. Costs are at list price. The change needed at least 9 working features to go on. Runs that hit the 40 minute limit for one turn are counted: one with the current rules, one with change 1.

## The change

After building, reread the original request sentence by sentence, name the test that proves each rule, and write the missing ones. The reason: Haiku checked its work against its own spec, so a rule the spec left out was lost.

**Haiku probably didn't follow it.** In the three practice runs with the change, no message or command shows it doing this step. Its reasoning isn't recorded, so this is not certain. Two of the three still broke a rule that the request states.

## What we learned

- **Haiku's own tests don't tell you whether a feature works.** With the current rules, all 6 runs that failed had passed their own tests and the VibeOps checks, and all 6 said they were done.
- **The next thing to try is a check, not advice.** For example: Haiku writes a table that links each sentence of the request to a test, and the VibeOps checks send the work back if a sentence has no test. This is an idea, not a result.

## What needs review

- **The hidden tests await Natu's review.** Agents wrote them and no person has checked them.
- An independent check found that 3 of 39 tests for one decision task ask for something the request doesn't state. Without them the count is 7 of 12 for both, so the conclusion is the same.

## What this can't show

- **Small gains or losses.** With 12 runs against 12, a real difference below about 25 points will mostly be missed.
- **That the loop can't work.** It had money for one change. The $40 limit was my choice, and runs cost about twice what I expected.
- **Anything on the held-out tasks.** They are for a kept change only, so nobody has run them. They can still be used.
- Whether any of this holds for other models, other code or a person reviewing the spec.

All 30 runs cost $31.93, including 6 practice runs that count in no comparison. Every attempt is in [`log.md`](log.md), and the plan written before the first run is in [`README.md`](README.md).

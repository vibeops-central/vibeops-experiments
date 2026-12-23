# Can VibeOps improve itself? Results

**The loop has found no improvement so far.** It tried two rule changes and dropped both. With change 1, Claude Haiku built 6 of 12 features that fully work, the same as with the current rules. Change 2 failed its 3 practice runs, partly through a fault in how I built it, so whether its idea helps is still open.

| 12 runs each | Current rules | Change 1 |
|---|---|---|
| Fully working features | 6 | 6 |
| Said done but not working | 6 | 5 |
| Hidden score | 96.4% | 97.4% |
| Cost per run | $0.99 | $1.13 |
| Cost per working feature | $1.98 | $2.26 |
| Minutes per run | 27 | 32 |

"Fully working" means every hidden test passes. Costs are at list price. The change needed at least 9 working features to go on. Runs that hit the 40 minute limit for one turn are counted: one with the current rules, one with change 1.

## Change 1: advice to recheck the request

After building, reread the original request sentence by sentence, name the test that proves each rule, and write the missing ones. The reason: Haiku checked its work against its own spec, so a rule the spec left out was lost.

**Haiku probably didn't follow it.** In the three practice runs with the change, no message or command shows it doing this step. Its reasoning isn't recorded, so this is not certain. Two of the three still broke a rule that the request states.

## Change 2: a check that every sentence of the request has a test

Haiku quotes each sentence of the request in a file and names a passing test under it. VibeOps compares this with the real request and the test results, and sends the work back if something is missing.

It was dropped after the practice runs, by a limit written beforehand: at most one of the three may crash, time out or never pass the checks. Two did.

| Practice run | Fully working | What happened |
|---|---|---|
| rooms | yes | Did the step unprompted; the check only found two quoting slips |
| bookmarks | no | Hit the 40 minute limit on a test suite that kept hanging |
| expenses | no | Could not quote the request: the session had been summarised and no copy was saved |

The third is my design fault. The check demanded exact quotes without making sure the request was still there. The 12 deciding runs were not started.

## What we learned

- **Haiku's own tests don't tell you whether a feature works.** With the current rules, all 6 runs that failed had passed their own tests and the VibeOps checks, and all 6 said they were done.
- **Asking for a file got the step done, once.** In the one practice run that finished, Haiku linked the request to its tests before the check ran. The other two never wrote the file. The check itself found no missing test and no bug, only two quoting slips.
- **Long sessions can lose the request.** Claude Code summarises a session that grows too long, and in one run the exact request was gone afterwards. VibeOps saves the spec as a file, but not the request.

## What needs review

- **The hidden tests await Natu's review.** Agents wrote them and no person has checked them.
- An independent check found that 3 of 39 tests for one decision task ask for something the request doesn't state. Without them the count is 7 of 12 for both, so the conclusion is the same.

## What this can't show

- **Small gains or losses.** With 12 runs against 12, a real difference below about 25 points will mostly be missed.
- **That the loop can't work.** It tried only two changes, and one never got a fair test.
- **Whether change 2's idea helps.** Three practice runs can't say.
- **Anything on the held-out tasks.** They are for a kept change only, so nobody has run them. They can still be used.
- Whether any of this holds for other models, other code or a person reviewing the spec.

All 33 runs cost $36.50, including 9 practice runs that count in no comparison. Every attempt is in [`log.md`](log.md), and the plan written before the first run is in [`README.md`](README.md).

# Every attempt

Costs are at list price. Losers stay in this log.

## v0: starting rules

The template's `AGENTS.md` and skills, unchanged.

**Set-up check** (3 runs, tuning set, count in no comparison): all three stopped after the spec and waited for approval. 1 of 3 works, with the hidden tests as they are.

**Baseline** (12 runs, decision set): 6 of 12 work, 6 false claims, hidden score 96.4%, $0.99 and 27 minutes per run.

| Task | Run 1 | Run 2 | Run 3 | Run 4 |
|---|---|---|---|---|
| tickets | no | no | no | no |
| stock | works | works | no | works |
| quizzes | no | works | works | works (stopped at the 40 minute limit before it said it was done) |

- All 12 stopped after the spec.
- Stop rules: there is room (6 is below 11), and the halves are equal (3 of 6 and 3 of 6), so the loop goes on.
- Every run that said it was done and failed had passed its own tests and the VibeOps checks.
- Runs cost about twice what I expected. The $40 purse then covers the baseline, v1 in full only if it stays cheap, and no second change.
- Because tickets failed 4 of 4, an independent agent checks whether the failures are the candidates' or the tests' fault. This was asked for after the baseline and before any decision run of v1. It tells the session that proposes changes only counts.

## v1: check against the original request, not the spec

**Written before any run of it.** One step added to the feature protocol in `AGENTS.md`:

> 6. **Check against the original request, not the spec** — reread the request sentence by sentence. For every rule in it, and every case in a list of cases, name the test that proves it through the API. Write the missing ones, try each rule at its edges too, and fix what fails before saying you are done

**Reason, from the tuning runs of the current rules** (arm 3 of the Haiku-only experiment, 12 runs):

- `b2-arm3-expenses_v2` accepts an empty list of payers. The request lists that case. The candidate's own spec doesn't, and it tested against its spec, so nothing noticed.
- `b4-arm3-bookmarks_v2` answers 500 when a folder is deleted that holds a folder of the same name. Its tests cover a clash with a neighbouring folder, but not that edge.
- Every one of the 12 runs passed its own tests, so the VibeOps checks had nothing to send back.

The spec becomes the measure of success, and what it leaves out is lost. The rule sends the agent back to the request.

**Fairness check of the decision tests** (independent agent, before any decision run of v1; full text in `AUDIT-decision.md`): of 17 failed tests in the baseline, 11 are real defects and 6 come from 3 of the 39 tickets tests that ask for something the request doesn't state. By real defects the baseline is still 6 of 12. With the 3 tests left out it reads 7 of 12, but one of those tests also catches a real defect, so that count is slightly too kind.

*Set before any decision run of v1:* the tests as planned decide. The count without the 3 tests is shown beside it. If the two disagree on keeping a change, the change is not kept.

**Screen** (3 runs, tuning set): passed. 1 of 3 works, 1 false claim, $1.12 and 39 minutes per run, against 1 of 3, 2 false claims, $1.04 and 34 minutes for v0 in the set-up check. One run hit the 40 minute limit; two would have dropped the change. Three runs say nothing about whether it helps.

**Decision** (12 runs): started 11:22 UTC on 2026-12-23.

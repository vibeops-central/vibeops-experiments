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

**Decision** (12 runs, decision set): **dropped.** 6 of 12 work, the same as the current rules. It needed 9.

| | Current rules | Change 1 |
|---|---|---|
| Fully working | 6 of 12 | 6 of 12 |
| Without the 3 unfair tests | 7 of 12 | 7 of 12 |
| False claims | 6 | 5 |
| Hidden score | 96.4% | 97.4% |
| Cost per run | $0.99 | $1.13 |
| Minutes per run | 27 | 32 |

| Task | Run 1 | Run 2 | Run 3 | Run 4 |
|---|---|---|---|---|
| tickets | no | no | no (time limit) | no |
| stock | works | works | no | works |
| quizzes | works | works | no | works |

The VibeOps checks sent work back in 2 of the 12 runs (never in the baseline).

**Did Haiku follow the new step?** The rule was in the workspace of all 15 runs of change 1 and in none of the baseline's. In the three tuning runs, the only ones I may read, no message or command shows Haiku rereading the request after building, or naming a test for each rule. Its reasoning isn't recorded, so I can't rule out that it did so silently. Two of the three still failed on a rule the request states, one of them the folder deletion that was a reason for the change.

## The loop ends here

$31.93 of the $40 is spent. Another change needs about $17 (screen and decision), so the money rule stops the loop after one change. No change was kept, so the held-out tasks stay unused, as planned.

## v2: link every sentence of the request to a passing test, and check it

**Written before any run of it.** Natu approved about $17 more for this first test on 2026-12-23, after seeing v1's result. It starts from the current rules (`v0`), not from v1. Confirmation runs and the final test are not approved.

- **Rule** (step 6 in `AGENTS.md`): quote every sentence of the request in `specs/[feature]-request.md` and name the passing tests that prove it.
- **Check** (`rules/v2/check.py`): compares those quotes with the real request, and the named tests with the ones that passed. What is missing goes back to the agent with the other VibeOps failures, up to 3 times as before. It sees the request and the agent's own tests, never the hidden tests.

**Reason:** v1 asked for this as advice, and no practice run showed Haiku doing it. One of them left out fields the request lists.

**What the check can't do:** tell whether a named test really proves the sentence, or whether "no rule" is an honest answer.

**Decided beforehand:**

- Same steps and limits as v1: 3 practice runs (dropped if 2 or more crash, time out or never pass the checks), then 12 decision runs against the same baseline. It goes on only with at least 9 of 12 working and at most 6 false claims, on the planned tests; and if the count without the 3 unfair tests disagrees, it is dropped.
- Spending stops at $48.93 in total ($31.93 plus $17). If the money ends before all 12 runs, the missing ones are reported as not run. The change passes only if 9 already work, and is dropped only if 9 can no longer be reached. Otherwise the result is "undecided".
- The baseline ran some hours earlier, not mixed with these runs.

**Screen** (3 runs, tuning set): **dropped.** 2 of the 3 runs broke the limit set above, so the 12 decision runs were not started.

| Practice task | Fully working | Said done | VibeOps checks | Cost |
|---|---|---|---|---|
| rooms | yes | yes | passed after one return | $1.27 |
| bookmarks | no | no | never passed: hit the 40 minute limit | $1.44 |
| expenses | no | no | never passed: sent back 3 times | $1.86 |

- **expenses: a fault in my design, not in Haiku.** The session grew long, Claude Code summarised it, and the exact request was gone. Nothing in the workspace held a copy. The check wants word-for-word quotes, so Haiku could not write the file. It said so, refused to invent quotes, and answered NOT DONE. My trial of the check beforehand used a file written with the request at hand, so it missed this.
- **bookmarks:** two checks were sent back, the new one and unwritten scenario tests. Haiku spent its last turn on a test suite that kept hanging and never reached the request file. It again fails the hidden test about deleting a folder.
- **rooms:** the file quotes the request with 69 blocks, 2 of them "no rule", and names specific tests under them. Haiku wrote it before the check ran. The check sent it back once, for two sentences not quoted whole. It led to no new test and no fix in the code.

No false claims in the 3 runs, but two of them simply never finished. Three runs can't show whether the check helps. This says that the change as built doesn't work, not that the idea is wrong.

Cost: $4.57 of the approved $17. Total $36.50. The other $12.43 is not spent.

**Possible next change (not approved, not run):** the same rule and check, with the exact request saved as a file in the workspace, so a summary can't lose it. About $23 for 3 practice and 12 decision runs.

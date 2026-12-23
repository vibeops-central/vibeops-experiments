# Experiment: haiku-vs-sonnet (pre-registration)

**Status: stopped after the trial, because there was no gap for VibeOps to close. See [TRIAL.md](TRIAL.md).** A smaller [Haiku-only experiment](#haiku-only-experiment-planned-2026-12-23-before-any-of-its-runs) followed it: **VibeOps did not improve Haiku**, with two limits that matter. See [HAIKU-VIBEOPS.md](HAIKU-VIBEOPS.md). The rest of this page is the plan, written before any candidate run. Later changes are listed under [Changes](#changes), with the date and the reason.

## Question

Does VibeOps make Claude Haiku build features as well as Claude Sonnet, and what does each working feature cost?

## Arms

| # | Arm | Model | What it gets |
|---|---|---|---|
| 1 | Haiku alone | Haiku | The application and the task. No VibeOps guidance or checks. |
| 2 | Sonnet alone | Sonnet | The same as arm 1. |
| 3 | Haiku + VibeOps | Haiku | AGENTS.md, skills, spec first, and checks that send failing work back. |
| 4 | Haiku, same money | Haiku | Arm 1, then "Check your work and continue" until it has spent about what arm 3 spent. |
| 5 | Sonnet + VibeOps | Sonnet | Arm 3 with Sonnet. |

Comparisons: 2 − 1 is the gap. **3 − 1 is what VibeOps does for Haiku (primary).** 3 − 4 separates VibeOps from simply trying more. 5 − 2 shows whether VibeOps also lifts Sonnet, in which case Haiku has not caught up with a Sonnet that uses it.

### Held fixed

| | |
|---|---|
| Models | `claude-haiku-5-5`, `claude-sonnet-5-6` (current versions on 2026-12-22) |
| Effort | `medium` for both, the default of both models |
| Claude Code | 2.1.356, headless (`claude -p`) |
| Tools | Bash, Read, Edit, Write, Glob, Grep, Skill. No subagents, web or MCP servers |
| Application | `fastapi-vibeops-template` at `47d1c29` |
| VibeOps | `fastapi-vibeops-template` at `713f4ed` |
| Limits per run | 40 minutes a message, 90 minutes in all (20 and 45 in the first trial), $1.00 (Haiku) or $2.50 (Sonnet) |

**Two template commits, not one.** The template's `main` branch has the current AGENTS.md and skills but no application. The only application with the layers AGENTS.md describes is on the `CLAUDE_AGENT` branch. So all arms start from the application at `47d1c29`, and arms 3 and 5 add the VibeOps files from `713f4ed`.

**What "VibeOps removed" means.** Arms 1, 2 and 4 lack `AGENTS.md`, `CLAUDE.md`, both skills folders, `specs/`, `tests/bdd/` and the `Makefile`. They keep the same application, its unit and integration tests and the same installed tools (pytest, ruff, mypy, alembic).

### How VibeOps is run in arms 3 and 5

1. The task is sent. AGENTS.md tells the agent to write a spec and Gherkin scenarios, then stop for approval.
2. The runner always answers `proceed`. No person reviews the spec, so this tests VibeOps without its human review step.
3. When the agent stops, the runner runs the checks AGENTS.md and the testing skill ask for. A failure goes back to the agent with the output, at most 3 times: a new spec exists; new Gherkin scenarios exist; no existing test was deleted; all tests pass; every scenario has a running test; coverage of `src/services` is at least 80%; ruff finds no more problems than the 13 the application starts with; mypy passes.

The template describes these checks but ships no tool that runs them (`vibecheck` is mentioned but is not in the repository), so `runner/gates.py` implements them. **The checks never see the hidden tests.**

### How the money is matched in arm 4

In the full run each arm 4 run is paired with an arm 3 run on the same task that finished earlier. Arm 4 gets the neutral message until its spending reaches its partner's, at most 12 times.

## Tasks

New feature requests for the same application, none taken from the earlier experiments (which used registration and login, and a status-code fix). The full texts are what the candidates get, inside `prompts/common.md`, which is the same for every arm.

| | Task | Why it is harder |
|---|---|---|
| 1 | [Bookmarks](tasks/bookmarks_v2/task.md) | Folders, sharing, a search language, stable paging, a trash |
| 2 | [Meeting rooms](tasks/rooms_v2/task.md) | Time zones, weekly series, closures, a waiting list, simultaneous requests |
| 3 | [Group expenses](tasks/expenses_v2/task.md) | Exact money splitting, currencies, history, closed periods, safe retries |

These are the harder versions made after the first trial. The first trial used [bookmarks](tasks/bookmarks/task.md), [rooms](tasks/rooms/task.md) and [expenses](tasks/expenses/task.md); see [Changes](#changes).

## Scoring

**Hidden tests (main score).** Written from each task's text before any run. They use only the HTTP API, so any internal design can pass. A test function counts as passed only if all of its cases pass, so each behaviour has the same weight. A run's *hidden score* is the share passed. A feature is **working** only if every hidden test passes. [VALIDATION.md](tasks/VALIDATION.md) shows that a good solution passes and broken ones fail.

**Planted bugs.** Up to 5 small bugs are planted, one at a time, in the source files the agent wrote or changed: a flipped comparison, a skipped check, an off-by-one, a dropped call and so on, chosen by a seeded random draw. A bug counts only if it breaks at least one hidden test that passed and at most a quarter of them. It is caught if a test in the agent's own suite that passed before now fails.

**Recorded for every run:** hidden score, the agent's own test result, whether it said it was done, attempts (messages sent), tokens, list-price cost, time and exit state. Crashes, timeouts and budget stops stay in the results, scored on whatever is in the workspace.

**Cost** is Claude Code's list-price figure, cross-checked against a separate calculation from the token counts. The sign-in is a Claude account, so this is what the tokens would cost at list price, not what was billed.

## Analysis

Tasks count equally: averages are taken per task, then across tasks. Intervals are 95% bootstrap intervals that resample runs within each arm and task (10,000 draws).

- **Gap:** hidden score of arm 2 − arm 1.
- **Share of the gap closed:** (arm 3 − arm 1) ÷ (arm 2 − arm 1), reported only if the interval of the gap is above zero. Otherwise there is no gap to close, and only the differences are reported.
- **Cost per working feature:** all the money an arm spent, failures included, divided by its working features. With none, it is reported as "none for $X".

| Result | Rule |
|---|---|
| VibeOps **closes the gap** | At least 80% closed, with the whole interval above 50% |
| VibeOps **narrows the gap** | The interval of arm 3 − arm 1 is above zero, but the rule above is not met |
| **No effect found** | The interval of arm 3 − arm 1 includes zero |
| **No useful effect** | As above, and the whole interval of the share closed is below 25% |
| VibeOps **hurts** | The interval of arm 3 − arm 1 is below zero |

A gain in arm 3 is credited to VibeOps rather than to extra spending only if the interval of arm 3 − arm 4 is also above zero.

## Trial

Arms 1 and 2, 5 runs each (bookmarks 1, rooms 2, expenses 2), at most $10 at list price. There **is a gap** if Sonnet's hidden score is at least 5 percentage points above Haiku's, averaged over tasks. If not, the tasks are made harder once and the trial is repeated within the same $10. If there is still no gap, the experiment stops.

Trial runs never count in the final result. The number of runs for the full experiment is set from the trial's spread, and approved by the owner before it starts.

## Full run (not started: the trial found no gap)

All five arms in mixed order, at most $25 at list price, stopping at the cap.

## Haiku-only experiment (planned 2026-12-23, before any of its runs)

The trial left no gap to close, but Haiku shipped 2 of 5 harder features with a bug while saying it was done. The owner asked for a follow-up: **does Haiku improve with VibeOps?**

- **Arms:** 1 (Haiku alone), 3 (Haiku + VibeOps) and 4 (Haiku with the same money, no VibeOps), as defined above. No Sonnet runs.
- **Tasks and hidden tests:** the three harder tasks exactly as they stand after the trial. They will not be changed. If a hidden test turns out to reject an answer that the text allows, it stays as it is and the result is reported both ways.
- **Runs:** 12 per arm (4 per task), 36 in all, in 4 blocks. Each block has every arm and task once, in a random order fixed by a seed. Each arm 4 run starts after the arm 3 run of the same block and task, and gets the neutral message until it has spent as much.
- **Stop rule:** all 36 runs, or $25 at list price, whichever comes first. No run starts if it could pass the cap. There is no early stop for a good or bad result. If the cap stops it, every finished run still counts.
- **Main measure:** the share of features that fully work (all hidden tests pass), arm 3 against arm 1.
- **Also reported side by side for each arm:** false claims (said `DONE`, but not working), hidden score, cost per run and per working feature, minutes, messages, the agent's own test result and planted bugs caught.
- **Test:** arms are shuffled 10,000 times within each task (two-sided permutation test); intervals are the bootstrap intervals described above. With 4 runs per arm and task the bootstrap intervals are too narrow, so the p-value decides.

| Result | Rule |
|---|---|
| VibeOps **improves** Haiku | More working features in arm 3 than in arm 1, p below 0.05 |
| VibeOps **hurts** Haiku | Fewer, p below 0.05 |
| **No clear effect** | Anything else. That is not proof of no effect |

The gain is credited to VibeOps, not to extra spending, only if arm 3 also beats arm 4 with p below 0.05.

**What 12 runs can show:** only a very large effect, about 60% to 100% working features, or about 7 points of hidden score. The trial's runs are not counted.

**Changes to the set-up, all before the first run:** Claude Code is 2.1.357, a frozen copy, because this machine was updated after the trials. The spending limit per run is $1.50 for every arm (was $1.00), because VibeOps adds messages. First, one arm 3 and one arm 4 run on the *first* trial's bookmarks task check that the runner works. They count towards the $25 but not in the results.

**What the set-up check led to (2026-12-23, still before the first counted run):**

- **Arm 4 could not spend its money.** In one long conversation Haiku soon answers "nothing to do": 30 messages reached $0.09 of $0.48. Now each neutral message starts a fresh conversation in the same workspace, with the task text and "You have already worked on this feature in this repository. Check your work and continue." It can send up to 60 of them and starts no new one after 100 minutes. If a run still ends short of its target, the report says by how much.
- **Two VibeOps checks gave false alarms.** The scenario check did not recognise titles with a hyphen or apostrophe, and the coverage check missed lines that run after a database call. Both are fixed. They would have sent arm 3 back for problems it did not have.

## Isolation

Each candidate is a separate headless Claude Code process with a fresh workspace, home folder and configuration (`runner/sandbox.py`). Claude Code signs in with this session's own sign-in, without an API key. What the model does is confined:

- Every shell command runs as an unprivileged user in its own namespaces, with no network. `/home`, `/root`, `/tmp` and `/srv` are empty there, so this repository, the hidden tests, other runs, personal settings and the sign-in are not there.
- The file tools work inside the workspace only. Refused calls are recorded.
- No memory, no user settings, no MCP servers and no bundled skills beyond the two Claude Code always loads (`doctor`, `plugin-authoring`), which are the same in every arm.

## Known limits

- Three features in one small FastAPI application, one effort level and one version of each model. Other work may turn out differently.
- The hidden tests were written by Claude (Opus 5.6), as were the tasks and the runner. A rule read differently from the task's text would count against a candidate.
- Approval is automatic, so the value of a person reviewing the spec is not measured.
- Planted bugs are small mechanical changes, not the mistakes people typically make.

## Files

`tasks/` tasks, hidden tests, reference and broken solutions · `prompts/` every message sent to a candidate · `runner/` the gradflo project that runs, scores and tracks · `runs/` one folder per run with its record, diff and transcript

The runner was started with `gradflo new` (gradflo `07b0e06`, `classification` template, with the sample training script and container files removed). The gradflo template for agent experiments was not ready on 2026-12-22.

## Changes

**2026-12-22, after the first trial and before the second: harder tasks.** In [`001-trial`](runs/001-trial/) all ten runs, Haiku and Sonnet alike, passed every hidden test, so there was no gap to close. As planned, the tasks were made harder once. This was done **after seeing results**. The pass rates and one complaint about the setup (below) were known; no hidden test had failed, so there were no failures to aim at.

- `bookmarks_v2`, `rooms_v2` and `expenses_v2` replace the first three. They cover the same features with about twice as many rules, and the rules affect each other: folders, sharing, a search language and a trash; weekly series, closures and a waiting list; currencies, itemised bills, history and month closing. They also require the rules to hold when requests arrive at the same moment. The first three stay in `tasks/` as they were.
- The working notes in `prompts/common.md` now say that there is no PostgreSQL server and that checking on SQLite is enough. Two Haiku runs with a perfect score had answered `NOT DONE` and named PostgreSQL as what they could not check.
- Time limits doubled to 40 minutes a message and 90 minutes in all, because the tasks are bigger. The spending limits are unchanged.
- One hidden test may take at most 45 seconds, so that one endless request cannot cost a run its whole score.

**2026-12-22, during the second trial: one hidden test corrected.** The first `bookmarks_v2` run (Sonnet) failed two hidden tests because it answered 403, not 404, when a user tried to manage a folder that is shared with them. The task's text supports both answers, so the tests now accept both, for every arm. That run was scored again (34 of 36 before, 36 of 36 after); its `run.json` keeps the old result under `scored_before`.

**2026-12-22, during the second trial: a second hidden test corrected.** The first Haiku run of `bookmarks_v2` failed two hidden tests. One failure is a real bug and stands: deleting a folder that contains a folder of the same name gives a 500. The other was a 404 instead of a 422 for `folder=x`. The text can be read either way ("invalid values are a 422", "any other id is a 404"), so the test now accepts both, for every arm. That run was scored again (34 of 36 before, 35 of 36 after).

**A failure that was left as it is.** In `002-trial-harder-08` (Haiku, `rooms_v2`) six hidden tests fail for one reason: the code expects `scope` for rescheduling in the query string. The task lists it with the body fields, and mentions a query parameter only for cancelling. The rest of its rescheduling logic looks right. The failure counts, but the results are also reported without it.

**2026-12-22, last run of the second trial: lower spending limit.** Run 07 (Sonnet, `rooms_v2`) was held back because its $2.50 limit could have passed the $10 cap by $0.16. It ran last, with a limit of $2.30. It cost $0.60, so the limit had no effect.

**2026-12-23, first start of the Haiku-only experiment discarded.** The runner was stopped by hand within its first minute and restarted, because the first command would have been cut off after two hours. The six runs that had just begun had produced no finished message or score. They cost about $0.03, which is not counted in the $25.

**2026-12-23, how "said it was done" is counted, after 4 of the 36 runs (one of them arm 3).** The first arm 3 run ended without a status line, because the `proceed` message does not ask for one. Counting that as "did not say done" would flatter VibeOps. So the last `STATUS` line given in any message of a run counts, for every arm.

**2026-12-23, hidden tests that assume a type of id, found after 6 of the 36 runs.** The tasks never say what an id looks like, but a few hidden tests need text or UUID ids, so a correct solution with whole-number ids fails them. The first two arm 3 runs that failed (`b1-arm3-rooms_v2`, `b1-arm3-expenses_v2`) failed only for this. As planned, the hidden tests stay as they are and the result is reported both ways. `runner/any_id.py` scores every run of every arm a second time with the same tests, changed only to accept any type of id. The second version is the fairer one, and the report will say so. It changes no result of the harder trial.

**2026-12-23, found after the last of the 36 runs: the approval stop never happened.** All 12 arm 3 runs built the feature in the first message, because the working notes in `prompts/common.md` say "Implement the whole feature". The results stand, but they are not about VibeOps with its stop after the spec.

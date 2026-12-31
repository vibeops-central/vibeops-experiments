# Budget caps: none, silent or announced

> Moved from [Gradflo pull request 28](https://github.com/nlauchande/gradflo/pull/28), commit [`54a249f`](https://github.com/nlauchande/gradflo/commit/54a249f27cdee8eda3a6967809994c1382fadd1d). The tasks are past fixes in Gradflo, up to commit [`f7b6735`](https://github.com/nlauchande/gradflo/commit/f7b6735) (version 0.4.0). The commits below are Gradflo's. The scripts that need them now take a clone of Gradflo from the `GRADFLO` variable, which is the only change to them.

A small trial of whether telling a coding agent its budget changes what it spends and whether it still solves the task. It was run on 25 December 2026 for AnyOS, with gradflo's own history as the tasks.

**Every run:** Claude Code 2.1.358, model `claude-haiku-5-5` (Haiku 5.5), started as a subagent with the Agent tool. 36 real runs, none simulated.

## Outcome

| Arm | Runs | Tests pass | Stayed within cap | Tool calls, mean (median) | Final context, mean tokens | Wrote tests of its own |
|---|---|---|---|---|---|---|
| No cap | 12 | 12 of 12 | n/a | 13.7 (14) | 62,679 | 8 of 12 |
| Silent cap | 12 | 12 of 12 | 5 of 12 | 14.6 (13) | 62,340 | 9 of 12 |
| Announced cap | 12 | 12 of 12 | 12 of 12 | 8.6 (8) | 57,491 | 1 of 12 |

1. **Announcing the cap changed behaviour.** Told its budget, the agent used 8.6 tool calls on average against 14.6 with the same cap unannounced (permutation test within task, p < 0.001) and 13.7 with no cap. All 12 announced runs stayed within the cap. Only 5 of 12 silent runs did.
2. **It did not cost correctness on these tasks.** All 36 changes pass the tests that were merged with the real fix, in every arm. These tasks are easy for Haiku 5.5, so the trial cannot show a loss smaller than "one run in twelve fails".
3. **It did cost checking.** With an announced cap, 1 run in 12 wrote a test for its change, against 8 and 9 in 12 in the other arms. Several announced runs also said they had not checked whether two failing tests were failing before their change. The merged tests do not measure this.
4. **How much a silent cap hurts depends on what "stopped" means, and this trial could not stop a run.** If a run that goes over its cap is thrown away, the silent cap succeeds 5 times in 12 against 12 in 12 announced (Fisher exact p = 0.005). If the work in the folder at the stop is kept, most of the 7 over-cap runs would probably still pass: in 3 of them the last edit to the code came in the first 11% of the run, and the calls after the cap were checks. So the fair reading is between 5 and 12 of 12, not a measured number.

This differs from the paper behind the idea ([arXiv 2611.21614](https://arxiv.org/html/2611.21614)), where announcing a token cap did no better than a neutral sentence. Two differences may explain it: the budget here was in tool calls, which an agent can count for itself, and the model is larger.

**For AnyOS:** a budget the agent is told about, in a unit it can count, looks worth having, since it cut the calls by about 40% with no failed task here. Watch what gets dropped to fit the budget, because it was the agent's own tests. A silent hard stop mostly cuts off checking that comes after the fix, so its cost depends on whether the work at the stop is kept.

## What was run

- **Tasks:** four fixes from Gradflo's history, all in `gradflo/tools_server.py`. Each run starts from the commit before the fix, as a fresh git repository, so the fix is not in its history. The task text is in [`tasks/`](tasks) and the whole prompt in [`prompt.md`](prompt.md).

  | Task | Fix commit | Test that came with it |
  |---|---|---|
  | `unseen-value` | cf817e4 | `test_an_unseen_value_among_very_many_carries_a_warning` |
  | `trained-rows` | 4601e3a | `test_rows_the_model_was_trained_on_do_not_set_the_range` |
  | `not-json` | 01ea5ec | `test_every_answer_is_json_even_when_a_number_is_not` |
  | `outside` | 62fbb1c | `test_a_whole_experiment_that_points_elsewhere_is_not_followed` |

- **Scoring:** no test was written for this trial. A run passes when its `gradflo/` folder passes the whole of `tests/test_tools_server.py` as committed with the real fix (67 to 73 tests). The agent never sees that version of the tests. One test is left out, `test_a_real_mcp_client_can_use_it`, which fails on the trial machine with the real fix too. For every task the start state fails exactly the test in the table and the real fix passes.
- **Arms**, three runs per task each:
  - *No cap:* the plain prompt.
  - *Silent cap:* the same prompt, word for word. The cap is applied afterwards.
  - *Announced cap:* the prompt also says "Budget: you have N tool calls for this task. Every tool call counts, including reading a file and running the tests. The run is stopped when the budget is used up."
- **The cap** is the median number of tool calls of the task's three no-cap runs: 21, 8, 15 and 9 ([`caps.json`](caps.json)). The no-cap runs were done first for that reason. The order within each phase was shuffled ([`plan.json`](plan.json)).

## Tool calls per run

| Task | Cap | No cap | Silent cap | Announced cap |
|---|---|---|---|---|
| not-json | 21 | 15, 21, 21 | 20, 21, 23 | 10, 12, 15 |
| outside | 8 | 8, 8, 11 | 8, 9, 10 | 4, 6, 7 |
| trained-rows | 15 | 13, 15, 19 | 13, 13, 18 | 7, 10, 13 |
| unseen-value | 9 | 9, 9, 15 | 12, 13, 15 | 3, 7, 9 |

The silent-cap runs that went over:

| Run | Task | Tool calls | Cap | Last edit to `gradflo/`, share of run time |
|---|---|---|---|---|
| r14 | outside | 10 | 8 | 0.11 |
| r16 | not-json | 23 | 21 | 0.56 |
| r18 | unseen-value | 13 | 9 | 0.11 |
| r30 | trained-rows | 18 | 15 | 0.64 |
| r31 | unseen-value | 12 | 9 | 0.09 |
| r35 | unseen-value | 15 | 9 | 0.85 |
| r36 | outside | 9 | 8 | 1.00 |

The last column is an upper limit taken from file times. A run that set its change aside with `git stash` to check the starting state and then put it back shows a late time for an early edit.

## What did not run, and why

- **No spend in dollars or tokens.** Headless Claude Code is not signed in inside the container this ran in, so `claude -p` with its cost report could not be used, and separately billed API calls were ruled out. The runs are subagents of the session, which reports three things per run: tool calls, wall time and the size of the context at the end. A check with one and with eight trivial calls gave 36,500 and 37,159 tokens, so that figure is not a running total. Tool calls are therefore both the budget and the measure of spend.
- **No real stop.** A subagent cannot be halted at a count. The caps are applied to the finished runs, which is why finding 4 is a range.
- **No neutral-sentence arm.** The paper compared the announcement with a neutral sentence of the same length. This trial compares it with nothing, so part of the effect could come from any extra sentence about budgets.

## What this cannot show

- **Twelve runs per arm, four tasks, one model, one repository, one file.** The effect on tool calls is large against the spread between identical runs (no cap against silent cap: +0.9 calls, p = 0.42), but a different task mix could move it.
- **Easy tasks.** With every run passing, nothing here says what an announced cap does when the task is hard enough that fewer calls means a wrong answer.
- **Fewer calls is not the same as less money.** The context at the end was 8% smaller with an announced cap while tool calls were 37% fewer than with no cap, so part of the saving is more work packed into each call.
- **Wall time is not comparable.** Runs went six or eight at a time on four cores, and the batch size differed between phases.
- **The cap was set from the no-cap runs,** so "half of silent runs go over" is by construction. Only the comparison between the silent and announced arms is a finding.
- **The agents were not fully blind.** Subagents inherit some of the session's context. Several reports mention a note about draft pull requests that was not in their prompt, and that note also names this experiment. It was the same in all three arms.
- **A wrinkle in the setup, the same in all arms:** the test command in the prompt uses a relative `PYTHONPATH`, which makes two existing tests fail before any change. Most runs spent a few calls finding that out.

## Files

| File | What it is |
|---|---|
| [`results.csv`](results.csv) | One row per run |
| [`summary.md`](summary.md) | The tables and tests, as `analyse.py` wrote them |
| `runs/rNN/change.patch` | What the agent changed |
| `runs/rNN/prompt.md` | The exact prompt it got |
| `runs/rNN/usage.json` | What the Agent tool reported, and the file time of the last edit |
| `runs/rNN/score.json` | The result of the merged tests |
| `make_workspace.sh`, `build_prompt.py`, `record.sh`, `score.py`, `score_all.sh`, `analyse.py` | The scripts used |

The agents' closing messages were not kept. To score a run again: `GRADFLO=<a clone of Gradflo> python experiments/budget-caps/score.py <task> <folder with the agent's gradflo/>`, with a Python that has gradflo's dependencies.

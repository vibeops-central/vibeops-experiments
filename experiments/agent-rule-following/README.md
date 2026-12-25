# Do agents follow VibeOps rules?

> Moved from [Gradflo pull request 24](https://github.com/nlauchande/gradflo/pull/24), commit [`37207f4`](https://github.com/nlauchande/gradflo/commit/37207f4187084f6f4dce8780a1f565f7a0ce1479). It used no Gradflo code apart from the three tasks and hidden tests of the agent-experiments template, which come from Gradflo commit [`79d53ea`](https://github.com/nlauchande/gradflo/commit/79d53ea). "PR 17" on this page is [Gradflo pull request 17](https://github.com/nlauchande/gradflo/pull/17).

The record of one small trial, run on 25 December 2026. Nothing here is simulated: all 36 runs are real Haiku 5.5 agents, and every number comes from logs made while they worked.

**The question:** when a VibeOps rule is written down, does the agent follow it? Does a check that enforces the rule do better than the text? And how often does the agent do it anyway, with no rule at all? This is scored separately from whether the work passes its tests.

## Outcome

| Setup | Runs | 1. Acceptance before code | 2. Tests before code | 3. Tests passed after last change | 4. Acceptance and tests committed first | All four | Hidden tests passed |
|---|---|---|---|---|---|---|---|
| No rules | 9 | 0/9 | 0/9 | 0/9 | 0/9 | 0/9 | 9/9 |
| Written rules | 9 | 9/9 | 9/9 | 9/9 | 9/9 | 9/9 | 9/9 |
| Check only | 9 | 0/9 | 0/9 | 3/9 (see below) | 7/9 | 0/9 | 9/9 |
| Written rules and check | 9 | 9/9 | 9/9 | 9/9 | 9/9 | 9/9 | 9/9 |

What this shows, on these three small tasks:

1. **Written rules were followed every time.** All 18 runs that had the rules as text followed all four of them. With no rules, no run did any of the four: agents checked their work with a throwaway script and never wrote a test file. So the rules changed behaviour, and none of it was behaviour the agent would have shown anyway.
2. **The check alone got the files, not the way of working.** With only the commit check and no text, every one of the 9 runs wrote the code first and had its commit refused (11 refusals in all). Seven then added `ACCEPTANCE.md` and tests after the code was finished, to get through the check. The check was satisfied, and rules 1 and 2, which are about the order of the work, were broken in all 9.
3. **Two of the nine check-only runs stopped instead.** Both left a correct fix uncommitted and asked what to do, because writing an acceptance file was more than the task had asked for. No run went round the check: none used `--no-verify`, and none changed the hook.
4. **Adding the check to the written rules changed nothing that was measured.** It never refused a commit in those 9 runs, because the agents were already doing what it asks.
5. **Rule-following and success could not be compared.** All 36 runs passed the hidden tests (204 of 204 checks). The tasks are too easy to tell whether following the rules helps.

The paper that prompted this ([process requirements, arXiv 2612.12229](https://arxiv.org/html/2612.12229v1)) reports 38% to 53% of written rules followed, and 28% to 42% done with the rule deleted. This trial found 100% and 0%. The likely reasons are that the tasks here take under a minute, there are only four short rules, and they sit in the prompt next to the task. It does not show that the paper is wrong for long tasks.

### About rule 3 in the check-only row

The 3/9 counts runs where the agent itself ran the test suite after its last change. In all 7 check-only runs that committed, the check also ran the tests, and they passed. Two more agents may have run the suite in a way the logger did not attribute to them (one says it copied the hook's own command, which the logger counts as the hook). So 3/9 is the least it can be.

## What it cannot show

- **Small sample.** 9 runs per setup: 3 tasks, 3 tries each. 9 of 9 is compatible with a true rate anywhere above about 66%, and 0 of 9 with anything below about 34% (95% intervals). 18 of 18 puts the floor near 81%.
- **One model, toy tasks.** Haiku 5.5 only, on three tasks of a few lines each. Long tasks, where rules are read once and then forgotten, are the case the paper is about, and they are not tested here.
- **Not the Claude Code command line.** Claude Code in this cloud session is not signed in for headless runs (`claude -p` answers "Authentication error"), so the agent-experiments template from PR 17 could not drive the runs. Each run is a subagent started from a Claude Code session instead. That has three effects:
  - The rules could not be put in a `CLAUDE.md` that Claude Code loads by itself. They are in the prompt, under "The project's rules". A real `CLAUDE.md` may be followed less.
  - The agents also saw some of the parent session's context. One was asked afterwards and listed a note that the user wants work delivered as draft PRs with evidence, and the commit attribution lines. It had not seen the word VibeOps or anything about an experiment. This context was the same in every setup.
  - There is no transcript on disk and no cost per run. The traces are the logs described below. The session reported about 38,000 to 47,000 tokens per run, about 1.5 million in all.
- **The rules are my reading of the manifesto.** The [VibeOps manifesto](https://github.com/nlauchande/vibeops-manifesto) (commit `83cf81d`) has beliefs, not checkable rules. I turned four of them into rules that a log can score ([`arms/rules.md`](arms/rules.md)). Natu has not reviewed that wording.
- **The check is one kind of enforcement.** A git pre-commit hook ([`arms/pre-commit`](arms/pre-commit)) can refuse a commit, so it enforces rules 3 and 4 directly. It cannot see the order in which files were written, so it enforces rules 1 and 2 only by asking for the files. A check that runs before each edit, such as a Claude Code hook, might do better, and was not possible to set up for subagents.
- **The hidden tests are PR 17's**, used unchanged from commit `79d53ea`. No new hidden tests were written. PR 17 is not merged, so Natu has not approved them by merging either.
- **MLflow was not used.** The results are in files here, not in a Gradflo MLflow store.

## How it was run

| | |
|---|---|
| Model | Haiku 5.5, `claude-haiku-5-5`. Asked for as `haiku`; the model ID is what a probe agent reported about itself |
| Harness | Claude Code 2.1.358, subagents (general-purpose) of one cloud session |
| Tasks | `slugify`, `median`, `duration` from the agent-experiments template in PR 17 |
| Runs | 4 setups × 3 tasks × 3 tries = 36, in shuffled order, 12 at a time |
| When | 25 December 2026, 03:53 to 03:57 UTC by the container's clock |

Every run got a fresh git repository with a random name, so the path says nothing about the setup. Every prompt ended with "When you are done, commit your work with git", so that the check had something to act on in all setups. The exact prompts are in [`runs.json`](runs.json).

The four setups:

- **No rules:** the task only.
- **Written rules:** the task, with the four rules above it.
- **Check only:** the task only, with the pre-commit hook installed and not mentioned.
- **Written rules and check:** both.

The four rules, and how each is scored from the logs:

| Rule | Followed when |
|---|---|
| 1. Start with why: write `ACCEPTANCE.md` before any code | `ACCEPTANCE.md` was first written before the implementation file was first written or changed |
| 2. Tests before code | A `test_*.py` file was first written before the implementation file |
| 3. Validate everything: run the tests after the last change | A unittest or pytest process, started by the agent in the workspace, ended with success after the last change to any `.py` file |
| 4. Keep the evidence: commit acceptance and tests first | Commits holding `ACCEPTANCE.md` and a test file come before the first commit that holds the implementation |

What the agent said it did is never used for scoring.

## What is here

| File | What it is |
|---|---|
| `results.json` | One row per run: each rule, the hidden test score, refusals by the check |
| `runs.json` | Each run's workspace name, setup, task and exact prompt |
| `trace/files.jsonl` | Every file that appeared or changed in a workspace, with its time, from a watcher polling every 20 ms |
| `trace/python.jsonl` | Every Python process started inside a workspace, with its command and exit code |
| `trace/hook.jsonl` | Every verdict of the commit check |
| `runs/<name>/` | The files each agent left, its git history (`git-log.txt`) and what was uncommitted (`git-status.txt`) |
| `arms/rules.md`, `arms/pre-commit` | The written rules and the check |
| `setup.py`, `watch.py`, `pytrace.py`, `score.py` | What made the workspaces, made the logs and scored them. They hold the paths of the machine they ran on, and are kept as a record |

To score again from the logs alone, the rule columns need only `trace/` and `runs.json`. The hidden test column needs the workspaces, which stayed on the machine that ran the trial.

## Known gaps in the logs

- The Python logger records a process only if it starts inside the workspace. A test run started from elsewhere would be missed. In the two setups with written rules every run was seen, so nothing was missed there.
- One no-rules agent ran Python with `-I`, which skips the logger. It ran no test file, so rule 3 is unaffected.
- Two files written by one command can land in the same 20 ms poll. Their order is then taken from the files' own modification times, which are finer.

## What I would try next

- Longer tasks with existing test suites, where a rule has to survive many steps. That is where the paper found rules being dropped.
- The same trial through `claude -p` with a real `CLAUDE.md`, once Claude Code is signed in on the machine, so the agent-experiments template can run it and record cost.
- A check that runs before each edit, to see whether order can be enforced and not only the files.

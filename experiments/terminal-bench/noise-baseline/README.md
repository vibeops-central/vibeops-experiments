# Noise baseline: plain Haiku 5.5 twice on 10 Terminal-Bench tasks

> The raw logs are left out of this repository: `results/trials/` (the prompt, Harbor result and verifier output of every trial) and `results/docker-exec-trace.jsonl.gz` (every command run), 347 files, 1.3 MB. They are in Gradflo's repository, on the kept branch of [pull request 29](https://github.com/nlauchande/gradflo/pull/29) at commit [`30f4078`](https://github.com/nlauchande/gradflo/commit/30f407817e647360f546a13a29220ddf09b7d95a).

**Question.** How much does the score move when nothing changes? Run plain Haiku 5.5 twice on the same 10 tasks, three tries each, and compare the two runs.

**Outcome.** Haiku passed **0 of 59 graded trials** (run A 0/30, run B 0/29, one ungraded). The two runs agree exactly, but only because every trial failed. A pass rate stuck at zero has no spread to measure, so **this baseline cannot say how noisy a pass rate is in this setup**. It does say that a 10-task, 25-minute Haiku run here sits on the floor, which is what the four-way test then has to work with.

How the runs were made, and how they differ from a real Terminal-Bench run, is in [`../README.md`](../README.md). The main differences: subagents in a cloud session instead of Claude Code on the task machine, 25 minutes instead of 8 hours, and 10 hand-picked tasks.

## What ran

| | run A | run B |
|---|---|---|
| Model | `claude-haiku-5-5` (self-reported), Claude Code 2.1.358 | same |
| Tasks × tries | 10 × 3 = 30 trials | 10 × 3 = 30 trials |
| When (UTC, 2026-12-25) | 04:10 to 04:35 | 04:31 to 04:56 |
| Graded | 30 | 29 (one `VerifierTimeoutError` on music-harmony) |
| Passed | 0 | 0 |
| Ended by | agent said done, 30 of 30 | agent said done, 30 of 30 |
| Median agent time | 4.4 min | 4.7 min |

Everything was run: no trial was skipped for lack of usage.

## What the runs do show about noise

Terminal-Bench's own metric gives nothing, so I looked at a second number: the share of each verifier's individual checks that passed. This is my metric, not Terminal-Bench's, and checks within a task are not equally hard.

- **Run means:** 60% in run A and 59% in run B, over the 8 tasks whose verifier reports individual checks.
- **Four tasks gave the same share in all six trials** (photonic-waveguide-routing 86%, roy-polymorph-cn 67%, sound-change-cascade 71%, and foodstuff-beta-activity within one check). Haiku fails these the same way every time.
- **The other four moved between tries:** music-harmony from 0% to 77% across single trials, pretrain-shard-corruption 33% to 58%, production-planning 65% to 90%, cad-model 12% to 25%.
- **Largest gap between the two run means on one task:** 9 points (pretrain-shard-corruption, 42% against 33%).

So on this second metric, a difference of under about 10 points on one task, from three tries, is within what two identical runs produce. Full tables are in [`results/summary.md`](results/summary.md).

## What this can't show

- **Pass-rate noise.** Needs tasks where Haiku passes some of the time. A baseline on tasks where a model passes 30 to 70% of trials would be the useful one.
- **Anything about the full benchmark.** Vals AI reports Haiku 5.5 at 35.9% on all of Terminal-Bench 4.1. Zero here reflects this setup (25-minute cap, 10 tasks, subagent harness), and the agents stopped on their own after a median of under 5 minutes, far short of the cap.
- **Clean separation of the two runs.** They overlapped in time on one 4-core machine. Run A's launch message had no instruction about session tools and two of its agents posted a stray message to the project thread; run B's had one sentence telling agents to use only shell and file tools. I don't believe either changed a grade, since no trial came close to passing, but they are not identical conditions.

## Evidence

- `results/trials.csv`: one row per trial (reward, checks passed, minutes, tool calls).
- `results/trials/<run>/<trial>/` (not copied, see the top of this page): the prompt, Harbor's `result.json`, `verifier/reward-details.json` (each check with the verifier's reason), the tail of the verifier's output.
- `results/docker-exec-trace.jsonl.gz` (not copied, see the top of this page): every command each agent ran on its task machine.
- `results/usage/`: what the Agent tool reported per trial.

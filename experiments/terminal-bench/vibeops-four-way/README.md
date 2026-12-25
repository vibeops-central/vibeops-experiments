# Four-way test: Haiku 5.5 and Sonnet 5.6, with and without VibeOps rules

> The raw logs are left out of this repository: `results/trials/` (the prompt, Harbor result and verifier output of every trial) and `results/docker-exec-trace.jsonl.gz` (every command run), 694 files, 2.0 MB. They are in Gradflo's repository, on the kept branch of [pull request 30](https://github.com/nlauchande/gradflo/pull/30) at commit [`5a34e12`](https://github.com/nlauchande/gradflo/commit/5a34e12861efd233d43b35c7d7ae891003f86d78).

**Question.** What share of the gap between Haiku 5.5 and Sonnet 5.6 do the VibeOps rules close, with everything else held the same?

**Outcome.** **None of it, in this setup.** Haiku passed 0 trials with or without the rules. Sonnet passed 13 of 26 graded trials both ways. The gap is 50 points and the rules moved neither end of it.

| arm | trials | graded | passed | pass rate |
|---|---|---|---|---|
| Haiku 5.5, plain | 29 | 25 | 0 | 0% |
| Haiku 5.5, VibeOps rules | 29 | 26 | 0 | 0% |
| Sonnet 5.6, plain | 29 | 26 | 13 | 50% |
| Sonnet 5.6, VibeOps rules | 29 | 26 | 13 | 50% |

Share of the gap closed = (Haiku with rules − Haiku plain) ÷ (Sonnet plain − Haiku plain) = (0 − 0) ÷ (50 − 0) = **0%**.

How the runs were made, and how they differ from a real Terminal-Bench run, is in [`../README.md`](../README.md). The main differences: subagents in a cloud session instead of Claude Code on the task machine, 25 minutes instead of 8 hours, and 10 hand-picked tasks.

## What "VibeOps" was here

VibeOps exists as a manifesto (`nlauchande/vibeops-manifesto`, commit `83cf81d`), not as a rules file. The arm is [`arms/vibeops/CLAUDE.md`](arms/vibeops/CLAUDE.md): four rules in my wording, adapted from the [rule-following experiment](../../agent-rule-following/README.md) so the two can be compared, with file paths moved onto the task machine. The rules were pasted into the prompt as the project's CLAUDE.md. **They are text only. Nothing enforced them**, and Natu has not reviewed the wording.

The plain arms got the same prompt without that section. Model, Claude Code version (2.1.358), tasks, time limit and grader were the same in all four arms, and each wave ran all four arms side by side on the same tasks.

## What ran and what didn't

- **Planned:** 10 tasks × 3 tries × 4 arms = 120 trials.
- **Run: 116.** music-harmony got 2 tries instead of 3, because its verifier timed out on every four-way trial and a third try would have added nothing.
- **Graded: 103.** Thirteen trials have no grade (`VerifierTimeoutError`: all 8 music-harmony trials, the 4 foodstuff-beta-activity trials of wave 3, one sglang-qwen-burst trial). They are left out of pass rates, not counted as failures.
- **Excluded: 8.** In wave 1 the session's limit of 32 concurrent subagents left 8 Sonnet-with-rules trials with no agent at all. Their zero rewards are not results. They were rerun in wave 2 (`w2r-sonnet-vibeops`); the originals are kept in `results/trials/w1-sonnet-vibeops/` and listed in `results/usage/w1-not-started.json`.
- Waves ran 05:00 to 06:50 UTC on 2026-12-25. Nothing was cut for lack of usage.

## Per task

Passed / graded. Full tables are in [`results/summary.md`](results/summary.md).

| task | Haiku plain | Haiku + rules | Sonnet plain | Sonnet + rules |
|---|---|---|---|---|
| cad-model | 0/3 | 0/3 | 2/3 | 2/3 |
| foodstuff-beta-activity | 0/2 | 0/2 | 0/2 | 0/2 |
| interleaved-vigenere | 0/3 | 0/3 | 2/3 | 2/3 |
| music-harmony | ungraded | ungraded | ungraded | ungraded |
| photonic-waveguide-routing | 0/3 | 0/3 | 3/3 | 3/3 |
| pretrain-shard-corruption | 0/3 | 0/3 | 0/3 | 0/3 |
| production-planning | 0/3 | 0/3 | 1/3 | 0/3 |
| roy-polymorph-cn | 0/3 | 0/3 | 2/3 | 3/3 |
| sglang-qwen-burst | 0/2 | 0/3 | 0/3 | 0/3 |
| sound-change-cascade | 0/3 | 0/3 | 3/3 | 3/3 |

Sonnet with rules gained one pass on roy-polymorph-cn and lost one on production-planning. With three tries per task that is what two runs of the same arm would do.

## Did the agents follow the rules?

From the command traces (`results/trace.csv`): of 29 trials per rules arm, commands mentioned the checks folder in 28 (Haiku) and 29 (Sonnet), the acceptance file in 23 and 21, and the last-run file in 27 and 28. No plain-arm trial mentioned any of them. The trace only sees commands run on the task machine, so a file copied in from the agent's scratch folder is missed; treat the acceptance counts as a lower bound. The trace does not show whether the checks were written before the solution or were any good. Several agents said in their reports that they wrote checks after exploring, and many checks only confirmed the agent's own reading of the task.

So the rules were mostly followed and still changed no outcome. The Haiku reports suggest why: its failures were wrong approaches or wrong readings of the task (a wrong efficiency convention, a cipher never identified, a router that never found nine routes), and a self-written check built on the same misreading passes.

## Cost of the rules

- **Time:** median agent minutes went from 7.1 to 7.2 for Haiku and from 8.7 to 10.2 for Sonnet.
- **Tool calls:** median 13 to 15 for Haiku, 14 to 13 for Sonnet.
- **Stopping:** 6 Haiku-with-rules trials ran to the time limit without saying done, against 4 plain. In at least one of those the agent declined to say done because rule 3 says not to finish while a check fails. One Haiku-with-rules trial did nothing at all: it misread the deadline as already past.
- No token or dollar figures exist for these runs.

## A second look: share of checks passed

On my secondary metric (share of each verifier's checks that passed, over the 7 tasks graded in all four arms): Haiku plain 64%, Haiku with rules 59%, Sonnet plain 89%, Sonnet with rules 88%. The rules arm is a few points lower for both models. The noise baseline (`../noise-baseline/`) shows single tasks moving by up to 9 points between two identical runs, so I read this as no measurable effect, not as harm.

## What this can't show

- **Whether rules help where Haiku is close.** Haiku passed nothing, so there was no task where a little more care could tip a result. A fair test of "rules close the gap" needs tasks Haiku passes some of the time.
- **Anything about enforced gates.** These were text rules. A gate that refuses to finish until an outside check passes is a different treatment.
- **Anything about long runs.** With 25 minutes, time spent writing an acceptance file and checks comes straight out of solving time. With 8 hours it would not.
- **The full benchmark.** Vals AI reports 35.9% for Haiku 5.5 and 62.6% for Sonnet 5.6 on all 66 tasks. The 50-point gap here is on 10 hand-picked tasks and is not that 27-point gap.
- **Small effects.** With about 26 graded trials per arm, a pass rate of 50% has a 95% interval of roughly ±19 points. For Haiku, 0 of 26 rules out a true pass rate above about 11%.
- **A clean room.** Agents shared one loaded machine and could reach session tools; details are in `../README.md` and in `results/usage/w*-notes.json`. The same launch message was used in all four arms.

## Evidence

- `results/trials.csv`: one row per trial (arm, task, reward, checks passed, minutes, tool calls, `valid`).
- `results/trials/<wave>-<arm>/<trial>/` (not copied, see the top of this page): the exact prompt, Harbor's `result.json`, `verifier/reward-details.json`, the tail of the verifier's output.
- `results/trace.csv`: the rule signals taken from the commands each agent ran. The commands themselves are in `results/docker-exec-trace.jsonl.gz` (not copied, see the top of this page).
- `results/usage/`: what the Agent tool reported per trial, the 8 trials that never started, and notes on odd trials.

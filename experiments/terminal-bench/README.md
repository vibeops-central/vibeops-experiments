# Terminal-Bench trials run from a Claude Code cloud session

> First written in Gradflo's repository, as pull requests [29](https://github.com/nlauchande/gradflo/pull/29) (`noise-baseline/`) and [30](https://github.com/nlauchande/gradflo/pull/30) (`vibeops-four-way/`). Gradflo itself was not used in these runs. The raw logs of the trials are not copied here. Each experiment's page says where they are.

These experiments ran on 2026-12-25 inside one Claude Code cloud session, on Claude usage only (no API key, no separately billed charges). This page says how the runs were made and how that differs from a real Terminal-Bench run. Read it before trusting any number in the folders next to it.

## What ran

- **Benchmark:** Terminal-Bench 4.1 (`harbor-framework/terminal-bench`, tag `v4.1.0`, commit `4070d6c`), 10 of its 66 tasks.
- **Grading:** the official verifier of each task, run by Harbor 0.31.0 in the task's own Docker environment. The reward is 1 only when every check passes.
- **Agent:** a Claude Code subagent (Agent tool, `general-purpose`) inside the session, Claude Code 2.1.358. `model: haiku` reported itself as `claude-haiku-5-5` and `model: sonnet` as `claude-sonnet-5-6` (one Sonnet trial wrote `claude-sonnet-5-5`; the model was selected the same way for all of them).
- **How a trial works:** `harness/external_agent.py` is a Harbor agent that does no work itself. It starts the task's container, writes the task statement to a handoff folder and waits. A subagent then works on the container through `docker exec` and creates a `done` file, or the time limit ends the trial. Harbor then runs the verifier.

## How this differs from a real Terminal-Bench run

1. **Not the Claude Code harness on the task machine.** `claude -p` is not signed in inside cloud sessions, so the agent is a subagent of the session that ran the experiment. It works from outside the container, one `docker exec` per command.
2. **25 minutes per trial, not 8 hours.** The official agent timeout for these tasks is 28,800 s. Long tasks (a 35-minute training run, for example) cannot finish here.
3. **10 tasks, picked for convenience.** I took the tasks with the shortest expert-time estimates, ran the reference solution of 18 candidates and kept the first 10 whose reference solution graded 1.0 in this container. Five others failed in the verifier's sandbox and one failed outright; two were not finished. This is not a random sample of the 66.
4. **Images were changed.** Outbound HTTPS in the session goes through a proxy that re-signs TLS, so `harness/prepare_tasks.py` adds the proxy's CA bundle and the matching environment variables to every image. The reference `solution/` folder is removed from the task copies.
5. **Agents were not sealed off.** Subagents inherit part of the session's context. They could see the experiment's background notes, and the task copies with their tests sit on the same host; the prompt told them to stay inside their own folder. Several agents wrote scratch scripts to the host's `/tmp` anyway. I found no sign that any agent read the tests, but nothing prevented it.
6. **Agents could reach the project's messaging tools.** Two baseline agents posted a stray message to the project thread, one sent its report to another session, and several tried other session tools (most calls were refused by the session's permission check). From the second baseline run on, the launch message told agents to use only shell and file tools; a few still tried. The wording of that launch message is the one thing that differs between runs: none in baseline run A, one sentence in run B, a longer sentence in the four-way test. The task prompt itself (`prompt.md` in every trial folder) has the same template everywhere.
7. **A loaded machine.** 4 cores, with up to 32 trials at once. CPU-heavy tasks and some verifiers ran slowly; `VerifierTimeoutError` trials have no grade and are reported as ungraded, not as failures.
8. **No cost figures.** The Agent tool reports the subagent's final context size, tool calls and wall time, not tokens spent or dollars. `usage/` holds those three numbers per trial.
9. **No transcripts.** Subagent transcripts are not saved to disk. What is kept per trial: the prompt, Harbor's `result.json`, the verifier's per-check results and output tail, and every command the agent ran on the task machine (`docker-exec-trace.jsonl.gz`, from `docker events`).

## Reproducing

Paths in the scripts are the ones used in the session (`/home/user/vo`, `/home/user/handoff`). To rebuild the tables, first put the raw logs back (see above). To run new trials, roughly: start `dockerd` with a larger address pool (`--default-address-pool base=10.200.0.0/16,size=28`), `uv tool install harbor`, run `prepare_tasks.py` on a Terminal-Bench checkout, `start_job.sh JOB 1 N TASK...`, wait for the containers, `go.sh WAVE ARM=JOB...`, then launch one subagent per numbered prompt. At most 32 subagents run at once. `analyze.py` and `trace_stats.py` rebuild the tables from the raw logs:

```
python3 harness/analyze.py <experiment>/results/trials <experiment>/results/usage <experiment>/results
python3 harness/trace_stats.py <experiment>/results/docker-exec-trace.jsonl.gz <experiment>/results/trials.csv <experiment>/results/trace.csv
```

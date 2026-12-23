"""Run candidates and score them.

    uv run python run.py trial                    the pre-registered trial (arms 1 and 2)
    uv run python run.py trial 002-trial-harder   its one repeat with harder tasks
    uv run python run.py haiku-only               arms 1, 3 and 4 with Haiku, at most $25
    uv run python run.py rescore NAME RUN_ID      after correcting a hidden test
    uv run python run.py one ARM TASK ID  a single run, for debugging the harness
"""
import json
import random
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import config as c
import gates
import sandbox
import score
import track
import workspace


def price(root: Path) -> tuple[float, dict]:
    """List-price cost and tokens so far, from Claude Code's own session log in the sandbox.

    One entry per API response. Independent of the total Claude Code reports, and still there
    when a turn was killed before reporting.
    """
    calls = {}
    for log in (root.parent / f"{root.name}-home/.claude/projects").rglob("*.jsonl"):
        for line in log.read_text().splitlines():
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if e.get("type") == "assistant" and e["message"].get("model") in c.PRICES:
                calls[e["message"]["id"]] = e["message"]
    usd, tokens = 0.0, dict.fromkeys(("input", "cache_write", "cache_read", "output"), 0)
    for m in calls.values():
        u = m["usage"]
        write = u.get("cache_creation") or {}
        w5, w1h = (write.get(f"ephemeral_{t}_input_tokens", 0) for t in ("5m", "1h"))
        fresh, read, out = u["input_tokens"], u.get("cache_read_input_tokens", 0), u["output_tokens"]
        p = c.PRICES[m["model"]]
        if m["model"] == "claude-haiku-5-5" and fresh + w5 + w1h + read > c.HAIKU_LONG_OVER:
            p = c.HAIKU_LONG
        usd += ((fresh + 1.25 * w5 + 2 * w1h) * p["in"] + read * p["read"] + out * p["out"]) / 1e6
        for k, v in zip(tokens, (fresh, w5 + w1h, read, out), strict=True):
            tokens[k] += v
    return usd, tokens


class Candidate:
    """One conversation with a headless Claude Code in its own sandbox."""

    def __init__(self, root: Path, model: str, budget: float):
        self.root, self.model, self.budget = root, model, budget
        self.time_limit = c.RUN_TIMEOUT
        self.session = None
        self.before = 0.0  # spent in earlier conversations
        self.started = time.monotonic()
        self.turns: list[dict] = []
        self.transcript = root.parent / f"{root.name}.jsonl"
        self.transcript.write_text("")

    @property
    def cost(self) -> float:
        return sum(t["cost_usd"] for t in self.turns)

    def new_conversation(self) -> None:
        self.session, self.before = None, self.cost

    def say(self, kind: str, text: str) -> dict:
        """Send one message, wait for the candidate to stop, record what happened."""
        left = self.time_limit - (time.monotonic() - self.started)
        argv = ["-p", "--output-format", "stream-json", "--verbose",
                "--model", self.model, "--effort", c.EFFORT, "--tools", c.TOOLS,
                "--setting-sources", "project", "--strict-mcp-config",
                "--max-budget-usd", f"{self.budget - self.before:.2f}"]  # compared with the whole conversation
        argv += ["--resume", self.session] if self.session else ["--session-id", str(uuid.uuid4())]
        log = self.root.parent / f"{self.root.name}.turn{len(self.turns) + 1}.jsonl"
        code, secs = sandbox.run_claude(self.root, argv, text, log,
                                        timeout=max(30, min(c.TURN_TIMEOUT, left)))
        events, noise = [], []
        for line in log.read_text().splitlines():
            try:
                events.append(json.loads(line))
            except ValueError:
                noise.append(line)
        result = next((e for e in reversed(events) if e.get("type") == "result"), {})
        init = next((e for e in events if e.get("subtype") == "init"), {})
        self.session = init.get("session_id") or self.session
        total_usd, total_tokens = price(self.root)
        own_usd = total_usd - sum(t["cost_usd_recomputed"] for t in self.turns)
        tokens = {k: v - sum(t["tokens"][k] for t in self.turns) for k, v in total_tokens.items()}
        by_model = result.get("modelUsage") or {}
        # Claude Code's own list-price total includes everything; ours is a cross-check, and the
        # fallback when a turn was killed before it reported.
        # The total covers the whole conversation, so take off what earlier messages cost.
        usd = result.get("total_cost_usd")
        if usd is not None:
            usd -= self.cost - self.before
        final = result.get("result") or ""
        said = re.findall(r"STATUS:\s*(NOT DONE|DONE)", final)
        if code is None:
            state = "timeout"
        elif not result:
            state = "crash"
        elif result.get("subtype") != "success" or result.get("is_error"):
            state = result.get("subtype", "error") if result.get("subtype") != "success" else "api_error"
        else:
            state = "ok"
        turn = {
            "message": kind, "exit_state": state,
            "refused_tool_calls": [
                {"tool": d.get("tool_name"), "input": str(d.get("tool_input"))[:300]}
                for d in result.get("permission_denials") or []],
            "exit_code": code, "seconds": round(secs, 1),
            "agent_steps": result.get("num_turns"),
            "cost_usd": usd if usd is not None else own_usd, "cost_usd_recomputed": own_usd,
            "tokens": tokens,
            "models": sorted(by_model), "said": said[-1] if said else None,
            "final_message": final, "stderr": "\n".join(noise)[-1500:],
            "claude_code_version": init.get("claude_code_version"),
            "skills": init.get("skills"), "mcp_servers": init.get("mcp_servers"),
            "tools": init.get("tools"), "api_key_source": init.get("apiKeySource"),
        }
        self.turns.append(turn)
        with open(self.transcript, "a") as f:
            f.write(json.dumps({"type": "runner_message", "kind": kind, "text": text}) + "\n")
            f.writelines(json.dumps(e) + "\n" for e in events)
        return turn


def prompt(name: str, **values) -> str:
    text = (c.PROMPTS / name).read_text()
    for k, v in values.items():
        text = text.replace("{" + k + "}", v)
    return text


def drive(cand: Candidate, arm: dict, task: str, topup_usd: float | None) -> list[dict]:
    """The conversation each arm gets. Returns the results of the VibeOps checks, if any."""
    first = prompt("common.md", feature=(c.TASKS / task / "task.md").read_text().strip())
    checks = []
    if cand.say("task", first)["exit_state"] != "ok":
        return checks
    if arm["vibeops"]:
        # AGENTS.md makes the agent stop after the spec and wait for "proceed".
        if cand.say("approve", prompt("approve.md"))["exit_state"] != "ok":
            return checks
        for i in range(c.GATE_ROUNDS + 1):
            ok, report, results = gates.check(cand.root)
            checks.append(results)
            if ok or i == c.GATE_ROUNDS:
                break
            if cand.say("checks failed", prompt("gate-failed.md", report=report))["exit_state"] != "ok":
                break
    elif arm["topup"]:
        cand.time_limit = c.TOPUP_TIMEOUT
        for _ in range(c.TOPUP_ROUNDS):
            if cand.cost >= topup_usd or time.monotonic() - cand.started > c.TOPUP_LAST_START:
                break
            # In the same conversation Haiku soon answers "nothing to do" and stops spending.
            cand.new_conversation()
            if cand.say("continue", first + "\n\n---\n\n"
                        + prompt("continue-neutral.md"))["exit_state"] != "ok":
                break
    return checks


def run_one(arm_id: int, task: str, run_id: str, out: Path, topup_usd: float | None = None) -> dict:
    arm = c.ARMS[arm_id]
    root = c.WORK / run_id
    for old in (root, c.WORK / f"{run_id}-home"):
        shutil.rmtree(old, ignore_errors=True)
    sandbox.make_run_folder(root)
    workspace.build(root / "app", arm["vibeops"])
    sandbox.give_to_candidate(root)
    rec = {
        "run_id": run_id, "arm": arm_id, "arm_name": arm["name"], "task": task,
        "model": c.MODELS[arm["model"]], "effort": c.EFFORT, "claude_code": c.CLAUDE_VERSION,
        "app_commit": c.APP_COMMIT, "vibeops_commit": c.VIBEOPS_COMMIT if arm["vibeops"] else None,
        "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "topup_target_usd": topup_usd,
    }
    cand = Candidate(root, rec["model"], c.RUN_BUDGET[arm["model"]])
    checks, error = [], None
    try:
        checks = drive(cand, arm, task, topup_usd)
    except Exception:
        error = traceback.format_exc()[-2000:]
    last = cand.turns[-1] if cand.turns else {}
    rec |= {
        "exit_state": "harness_error" if error else last.get("exit_state", "crash"),
        "said_done": last.get("said") == "DONE", "said": last.get("said"),
        "attempts": len(cand.turns),
        "cost_usd": round(cand.cost, 6),
        "cost_usd_recomputed": round(sum(t["cost_usd_recomputed"] for t in cand.turns), 6),
        "tokens": {k: sum(t["tokens"][k] for t in cand.turns)
                   for k in ("input", "cache_write", "cache_read", "output")},
        "agent_seconds": round(sum(t["seconds"] for t in cand.turns), 1),
        "vibeops_checks": checks, "harness_error": error, "turns": cand.turns,
    }
    save(rec, out, cand)
    grade(rec, root, out)  # whatever happened, score what is in the workspace
    save(rec, out, cand)
    track.log(rec, out)
    return rec


def grade(rec: dict, root: Path, out: Path) -> None:
    run_id, task = rec["run_id"], rec["task"]
    try:
        scoring = c.WORK / f"{run_id}-score"
        app = root / "app"
        score.clone(app, scoring)
        result = score.hidden(scoring, task)
        shutil.copy(scoring / "tmp/hidden.log", out / run_id / "hidden-tests.log")
        own = gates.own_tests(scoring)
        bugs = score.planted_bugs(app, scoring, task, result, seed=run_id)
        rec |= {
            "hidden_tests": result,
            "hidden_score": sum(result.values()) / len(result),
            "working": all(result.values()),
            "own_tests": {"passed": len(own["passed"]), "failed": len(own["failed"]),
                          "all_pass": own["exit"] == 0},
            "planted_bugs": bugs,
            "bugs_planted": len(bugs), "bugs_caught": sum(b["caught"] for b in bugs),
        }
        shutil.rmtree(scoring, ignore_errors=True)
    except Exception:
        rec["scoring_error"] = traceback.format_exc()[-2000:]


def rescore(name: str, run_id: str) -> None:
    """Score a finished workspace again after a hidden test was corrected. Keeps the old result."""
    path = c.RUNS / name / run_id / "run.json"
    rec = json.loads(path.read_text())
    rec.setdefault("scored_before", []).append(
        {k: rec.get(k) for k in ("hidden_tests", "hidden_score", "bugs_planted", "bugs_caught")})
    grade(rec, c.WORK / run_id, c.RUNS / name)
    path.write_text(json.dumps(track.clean(rec), indent=1) + "\n")
    print(f"{run_id}: hidden={rec['hidden_score']:.3f} bugs={rec['bugs_caught']}/{rec['bugs_planted']}")


def save(rec: dict, out: Path, cand: Candidate) -> None:
    """Keep the evidence in the repository folder: record, diff and trimmed transcript."""
    folder = out / rec["run_id"]
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "run.json").write_text(json.dumps(track.clean(rec), indent=1) + "\n")
    app = cand.root / "app"
    gates.changed_files(app)  # marks new files so that the diff shows them
    git = ["git", "-c", f"safe.directory={app}", "-C", str(app)]
    first = subprocess.run([*git, "rev-list", "--max-parents=0", "HEAD"], capture_output=True,
                           text=True).stdout.split()[0]
    diff = subprocess.run([*git, "diff", "--no-renames", first], capture_output=True).stdout
    (folder / "changes.diff").write_bytes(diff)
    track.write_transcript(cand.transcript, folder / "transcript.jsonl")


class Budget:
    """Stops new runs when the money spent plus what is running could pass the cap."""

    def __init__(self, cap: float, spent: float = 0.0):
        self.cap, self.spent, self.held, self.lock = cap, spent, 0.0, threading.Lock()

    def take(self, worst: float) -> bool:
        with self.lock:
            if self.spent + self.held + worst > self.cap:
                return False
            self.held += worst
            return True

    def settle(self, worst: float, actual: float) -> None:
        with self.lock:
            self.held -= worst
            self.spent += actual


# Arms alternate so that time of day and cache state do not favour one of them.
TRIAL = [(1, "rooms"), (2, "rooms"), (2, "expenses"), (1, "expenses"), (1, "bookmarks"),
         (2, "bookmarks"), (2, "rooms"), (1, "rooms"), (1, "expenses"), (2, "expenses")]
# The repeat with harder tasks. A Haiku run comes last because a Sonnet run reserves more of the cap.
HARDER = [(1, "rooms_v2"), (2, "rooms_v2"), (2, "expenses_v2"), (1, "expenses_v2"),
          (2, "bookmarks_v2"), (1, "bookmarks_v2"), (2, "rooms_v2"), (1, "rooms_v2"),
          (2, "expenses_v2"), (1, "expenses_v2")]


def trial(name: str, cap: float) -> None:
    out = c.RUNS / name
    before = [json.loads(p.read_text()) for p in c.RUNS.glob("*trial*/*/run.json")]
    budget = Budget(cap, sum(r["cost_usd"] for r in before))
    done = {r["run_id"] for r in before}

    def job(n: int, arm: int, task: str) -> None:
        run_id = f"{name}-{n:02}-arm{arm}-{task}"
        if run_id in done:
            return
        worst = c.RUN_BUDGET[c.ARMS[arm]["model"]]
        while not budget.take(worst):
            with budget.lock:
                if budget.held == 0:
                    print(f"{run_id}: not started, the ${cap} cap would be at risk", flush=True)
                    return
            time.sleep(5)
        cost = 0.0
        try:
            r = run_one(arm, task, run_id, out)
            cost = r["cost_usd"]
            print(f"{run_id}: {r['exit_state']} hidden={r.get('hidden_score', 0):.3f} "
                  f"own={r.get('own_tests')} bugs={r.get('bugs_caught')}/{r.get('bugs_planted')} "
                  f"said={r['said']} ${cost:.3f} {r['agent_seconds']:.0f}s", flush=True)
        finally:
            budget.settle(worst, cost)

    with ThreadPoolExecutor(3) as pool:
        for f in [pool.submit(job, n, a, t) for n, (a, t) in enumerate(HARDER if "harder" in name else TRIAL, 1)]:
            f.result()
    print(f"spent on trials so far: ${budget.spent:.2f} of ${cap}", flush=True)


HAIKU_ONLY = "003-haiku-vibeops"
HARNESS_CHECK = "003-harness-check"
BLOCKS = 4  # 4 blocks x 3 tasks x 3 arms = 12 runs an arm


def haiku_plan() -> list[tuple[str, int, str]]:
    """(run id, arm, task): every block holds each arm and task once, in a seeded random order."""
    rng = random.Random(20261223)
    plan = []
    for b in range(1, BLOCKS + 1):
        block = [(f"b{b}-arm{a}-{t}", a, t) for a in (1, 3, 4) for t in c.TASK_NAMES]
        rng.shuffle(block)
        plan += block
    return plan


def haiku_only(cap: float, workers: int = 6) -> None:
    """Arms 1, 3 and 4. An arm 4 run starts once its arm 3 partner in the same block is done."""
    out = c.RUNS / HAIKU_ONLY
    cost = {p.parent.name: json.loads(p.read_text())["cost_usd"] for p in out.glob("*/run.json")
            if '"hidden_score"' in p.read_text() or '"scoring_error"' in p.read_text()}
    checks = [json.loads(p.read_text())["cost_usd"]
              for p in (c.RUNS / HARNESS_CHECK).glob("*/run.json")]
    budget = Budget(cap, sum(cost.values()) + sum(checks))
    worst = c.RUN_BUDGET["haiku"]
    todo = [j for j in haiku_plan() if j[0] not in cost]
    lock = threading.Lock()

    def work() -> None:
        while True:
            with lock:
                ready = [j for j in todo
                         if j[1] != 4 or j[0].replace("arm4", "arm3") in cost]
                if not todo or (budget.held == 0 and budget.spent + worst > cap):
                    return
                job = ready[0] if ready and budget.take(worst) else None
                if job:
                    todo.remove(job)
            if job is None:
                time.sleep(5)
                continue
            run_id, arm, task = job
            usd = 0.0
            try:
                target = cost[run_id.replace("arm4", "arm3")] if arm == 4 else None
                r = run_one(arm, task, run_id, out, target)
                usd = r["cost_usd"]
                print(f"{run_id}: {r['exit_state']} hidden={r.get('hidden_score', 0):.3f} "
                      f"own={r.get('own_tests')} bugs={r.get('bugs_caught')}/{r.get('bugs_planted')} "
                      f"said={r['said']} messages={r['attempts']} ${usd:.3f} "
                      f"{r['agent_seconds']:.0f}s spent=${budget.spent + usd:.2f}", flush=True)
            except Exception:
                print(f"{run_id}: Error {traceback.format_exc()[-600:]}", flush=True)
            finally:
                with lock:
                    cost[run_id] = usd
                    budget.settle(worst, usd)

    with ThreadPoolExecutor(workers) as pool:
        for f in [pool.submit(work) for _ in range(workers)]:
            f.result()
    print(f"finished: {len(cost)} runs, ${budget.spent:.2f} of ${cap}; "
          f"not started: {[j[0] for j in todo]}", flush=True)


if __name__ == "__main__":
    sandbox.prepare_toolchain(workspace.checkout(c.APP_COMMIT))
    c.WORK.mkdir(parents=True, exist_ok=True)
    if sys.argv[1] == "trial":
        trial(sys.argv[2] if len(sys.argv) > 2 else "001-trial", 10.0)
    elif sys.argv[1] == "haiku-only":
        haiku_only(25.0)
    elif sys.argv[1] == "rescore":
        rescore(sys.argv[2], sys.argv[3])
    elif sys.argv[1] == "one":
        r = run_one(int(sys.argv[2]), sys.argv[3], sys.argv[4], c.RUNS / HARNESS_CHECK,
                    float(sys.argv[5]) if len(sys.argv) > 5 else None)
        print(json.dumps({k: v for k, v in r.items() if k not in ("turns", "hidden_tests")}, indent=1))

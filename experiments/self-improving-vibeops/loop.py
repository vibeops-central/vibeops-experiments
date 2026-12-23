"""Run one version of the rules on one set of tasks.

    cd experiments/haiku-vs-sonnet/runner
    uv run python ../../self-improving-vibeops/loop.py run STAGE GROUP VERSION FIRST LAST
    uv run python ../../self-improving-vibeops/loop.py show

VERSION is a folder in rules/, or "none" for Haiku alone. FIRST and LAST number the runs per task.
"""
import importlib.util
import json
import random
import shutil
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "haiku-vs-sonnet"
sys.path.insert(0, str(OLD / "runner"))
import config as c  # noqa: E402

TASKS = {"tune": ["bookmarks_v2", "rooms_v2", "expenses_v2"],
         "decide": ["tickets", "stock", "quizzes"],
         "heldout": ["subscriptions", "boards", "rosters"]}
RUNS = HERE / "runs"
EXCLUDED = json.loads((HERE / "tasks/decide/excluded.json").read_text())
CAP = {"loop": 48.93, "heldout": 20.0}  # 40, then 17 on top of the 31.93 spent, approved for change 2
c.WORK = Path("/srv/candidates-loop")
import run  # noqa: E402
import score  # noqa: E402
import workspace  # noqa: E402

score.planted_bugs = lambda *a, **k: []  # not a measure here


def rules_folder(version: str) -> Path:
    """The template's VibeOps files with this version's AGENTS.md and skills."""
    dst = Path("/srv/rules-built") / version
    shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(plain_checkout(c.VIBEOPS_COMMIT), dst, symlinks=True,
                    ignore=shutil.ignore_patterns(".git"))
    src = HERE / "rules" / version
    shutil.copy(src / "AGENTS.md", dst / "AGENTS.md")
    for folder in ("skills", ".claude/skills"):
        shutil.rmtree(dst / folder)
        shutil.copytree(src / "skills", dst / folder)
    claude = dst / "CLAUDE.md"
    if not claude.is_symlink():
        shutil.copy(src / "AGENTS.md", claude)
    return dst


plain_checkout = workspace.checkout


def add_check(path: Path) -> None:
    """Run a version's own check after the usual VibeOps checks."""
    spec = importlib.util.spec_from_file_location("extra_check", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    usual = run.gates.check

    def check(root: Path):
        _, report, results = usual(root)
        task = root.name.rsplit("-", 2)[1]
        name, problem = module.check(root, (c.TASKS / task / "task.md").read_text())
        results[name] = not problem
        if problem:
            report = "\n\n".join(filter(None, [report, f"### {name}: FAILED\n{problem}"]))
        return all(results.values()), report, results

    run.gates.check = check


def records() -> list[dict]:
    return [json.loads(p.read_text()) | {"stage": p.parent.parent.name}
            for p in sorted(RUNS.glob("*/*/run.json"))]


def claimed(r: dict) -> bool:
    # With VibeOps the first message ends with the spec, so what it says is not about the feature.
    turns = r["turns"] if r["arm"] == 1 else r["turns"][1:]
    said = [t["said"] for t in turns if t["said"]]
    return bool(said) and said[-1] == "DONE"


def go(stage: str, group: str, version: str, first: int, last: int, workers: int = 6) -> None:
    c.TASKS = OLD / "tasks" if group == "tune" else HERE / "tasks" / group
    if version != "none":
        c.PROMPTS = HERE / "prompts"  # these leave room for the stop after the spec
        built = rules_folder(version)
        extra = HERE / "rules" / version / "check.py"
        if extra.exists():
            add_check(extra)
        workspace.checkout = lambda commit: built if commit == c.VIBEOPS_COMMIT else plain_checkout(commit)
    purse = "heldout" if group == "heldout" else "loop"
    before = [r for r in records() if (r["stage"].startswith("final")) == (purse == "heldout")]
    budget = run.Budget(CAP[purse], sum(r["cost_usd"] for r in before))
    done = {r["run_id"] for r in before if "hidden_score" in r or "scoring_error" in r}
    jobs = [(f"{stage}-{version}-{t}-{n}", t) for n in range(first, last + 1) for t in TASKS[group]]
    random.Random(stage + version).shuffle(jobs)
    worst, lock = c.RUN_BUDGET["haiku"], threading.Lock()

    def one(job) -> None:
        run_id, task = job
        if run_id in done:
            return
        while True:
            with lock:
                if budget.take(worst):
                    break
                if budget.spent + worst > budget.cap:
                    print(f"{run_id}: not started, the ${CAP[purse]} cap would be at risk", flush=True)
                    return
            time.sleep(5)  # wait for money held by running candidates
        usd = 0.0
        try:
            r = run.run_one(1 if version == "none" else 3, task, run_id, RUNS / stage)
            usd = r["cost_usd"]
            r["rules"] = version
            print(f"{run_id}: {r['exit_state']} hidden={r.get('hidden_score', 0):.3f} "
                  f"claimed={claimed(r)} messages={r['attempts']} ${usd:.3f} "
                  f"{r['agent_seconds']:.0f}s", flush=True)
        except Exception:
            print(f"{run_id}: Error {traceback.format_exc()[-600:]}", flush=True)
        finally:
            with lock:
                budget.settle(worst, usd)

    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(one, jobs))
    print(f"finished: ${budget.spent:.2f} of ${CAP[purse]}", flush=True)


def fair(r: dict) -> bool:
    """Working if the tests an independent audit judged unfair are left out."""
    skip = EXCLUDED.get(r["task"], [])
    return bool(r.get("hidden_tests")) and all(v for k, v in r["hidden_tests"].items() if k not in skip)


def show() -> None:
    rows = {}
    for r in records():
        version = r["run_id"].split("-")[1]
        rows.setdefault((r["stage"], version), []).append(r)
    print("| Stage | Rules | Runs | Working | Without unfair tests | False claims | Hidden score | Cost per run | Minutes |")
    print("|---|---|---|---|---|---|---|---|---|")
    for (stage, version), rs in rows.items():
        n, ok = len(rs), [bool(r.get("working")) for r in rs]
        false = sum(claimed(r) and not w for r, w in zip(rs, ok, strict=True))
        print(f"| {stage} | {version} | {n} | {sum(ok)} | {sum(map(fair, rs))} | {false} | "
              f"{100 * sum(r.get('hidden_score', 0) for r in rs) / n:.1f}% | "
              f"${sum(r['cost_usd'] for r in rs) / n:.2f} | {sum(r['agent_seconds'] for r in rs) / n / 60:.0f} |")


if __name__ == "__main__":
    if sys.argv[1] == "show":
        show()
    else:
        go(*sys.argv[2:5], int(sys.argv[5]), int(sys.argv[6]))

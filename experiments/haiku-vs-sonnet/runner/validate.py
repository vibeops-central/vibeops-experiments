"""Show that the hidden tests accept a good solution and reject broken ones. Uses no model.

    uv run python validate.py
"""
import json
import shutil
from concurrent.futures import ThreadPoolExecutor

import config as c
import sandbox
import score
import workspace


def scored(task: str, name: str, change=None, with_reference=True):
    root = c.WORK / f"validate-{task}-{name}"
    app = c.WORK / f"validate-{task}-{name}-src"
    shutil.rmtree(app, ignore_errors=True)
    workspace.build(app, vibeops=False)
    ref = c.TASKS / task / "reference"
    if with_reference:
        shutil.copytree(ref, app, dirs_exist_ok=True)
        env = app / "alembic/env.py"
        env.write_text(env.read_text().replace(
            "from src.models import user ", f"import src.{task}  # noqa: F401\nfrom src.models import user "))
    if change:
        path = app / f"src/{task}.py"
        text = path.read_text()
        assert text.count(change["old"]) == 1, (task, change["bug"], text.count(change["old"]))
        path.write_text(text.replace(change["old"], change["new"]))
    score.clone(app, root)
    result = score.hidden(root, task)
    shutil.rmtree(root)
    shutil.rmtree(app)
    return result


def main() -> None:
    sandbox.prepare_toolchain(workspace.checkout(c.APP_COMMIT))
    workspace.checkout(c.VIBEOPS_COMMIT)
    jobs = []
    for task in c.FIRST_TASKS + c.TASK_NAMES:
        jobs.append((task, "good solution", {"name": "good"}))
        jobs.append((task, "no feature at all", {"name": "none", "with_reference": False}))
        for i, b in enumerate(json.loads((c.TASKS / task / "broken.json").read_text())):
            jobs.append((task, b["bug"], {"name": f"broken{i}", "change": b}))
    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(lambda j: scored(j[0], **j[2]), jobs))
    lines, fine = ["# Do the hidden tests work?", "",
                   "Made by `validate.py`; no model involved. A solution \"works\" only if every "
                   "hidden test passes.", "",
                   "| Task | Solution | Hidden tests passed | Failing tests |", "|---|---|---|---|"], True
    for (task, label, _), r in zip(jobs, results, strict=True):
        bad = [k for k, v in r.items() if not v]
        fine &= (not bad) if label == "good solution" else bool(bad)
        shown = ", ".join(f"`{b}`" for b in bad[:4]) + (f" and {len(bad) - 4} more" if len(bad) > 4 else "")
        lines.append(f"| {task} | {label} | {len(r) - len(bad)} of {len(r)} | {shown or 'none'} |")
    lines += ["", f"**All as expected: {'yes' if fine else 'NO'}.**", ""]
    (c.TASKS / "VALIDATION.md").write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()

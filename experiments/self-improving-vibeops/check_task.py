"""Do a task's hidden tests accept the good solution and reject the broken ones? Uses no model.

    cd experiments/haiku-vs-sonnet/runner && nice uv run python ../../self-improving-vibeops/check_task.py decide TASK [good]
"""
import json
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "haiku-vs-sonnet/runner"))
import config as c  # noqa: E402

group, task = sys.argv[1:3]
SHARED = c.TASKS / "_shared"
c.TASKS = HERE / "tasks" / group
c.WORK = Path(f"/srv/check-{group}")  # apart from the candidates
c.WORK.mkdir(exist_ok=True)
if not (c.TASKS / "_shared").exists():
    (c.TASKS / "_shared").symlink_to(Path("../../../haiku-vs-sonnet/tasks/_shared"))
import score  # noqa: E402
import validate  # noqa: E402

inner = score.hidden


def hidden(root, name):
    result = inner(root, name)
    shutil.copy(root / "tmp/hidden.log", c.WORK / f"{root.name}.log")
    return result


score.hidden = hidden
jobs = [("good", {}), ("none", {"with_reference": False})]
jobs += [(f"b{i}", {"change": b})
         for i, b in enumerate(json.loads((c.TASKS / task / "broken.json").read_text()))]
if len(sys.argv) > 3:
    jobs = jobs[:1]
with ThreadPoolExecutor(2) as pool:
    for (name, kw), r in zip(jobs, pool.map(lambda j: validate.scored(task, j[0], **j[1]), jobs)):
        bad = [k for k, v in r.items() if not v]
        print(name, kw.get("change", {}).get("bug", ""), len(r) - len(bad), "/", len(r), bad[:6], flush=True)

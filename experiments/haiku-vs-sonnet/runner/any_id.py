"""Score finished runs again with hidden tests that accept any type of id.

    uv run python any_id.py 003-haiku-vibeops [001-trial ...]

The tasks never say what an id looks like, but a few hidden tests need UUID or text ids. The tests
themselves stay as planned. This writes a second score for every run, whatever its arm, to
runs/<name>/any-id.json. Only the id handling differs. Needs the workspaces in /srv/candidates.
"""
import json
import re
import shutil
import sys
from pathlib import Path

import config as c
import score

UNKNOWN = '''

def unknown(known):
    """An id that does not exist, of the same type as one that does."""
    if isinstance(known, int) or str(known).isdigit():
        return 2**31 - 7
    return uuid.uuid4()
'''
EXACT = {  # file -> replacements that must each match once
    "rooms_v2": [
        ('book(ana, {"id": str(uuid.uuid4())}, a, b, 404)', 'book(ana, {"id": unknown(r["id"])}, a, b, 404)'),
        ('f"/waitlist/{uuid.uuid4()}", 404', 'f"/waitlist/{unknown(w[\'id\'])}", 404')],
    "bookmarks_v2": [
        ('{"folder": str(uuid.uuid4())}', '{"folder": str(unknown(a[0]["id"]))}')],
    "expenses_v2": [],
}


def adapt(task: str, text: str) -> str:
    for old, new in EXACT[task]:
        assert text.count(old) == 1, (task, old)
        text = text.replace(old, new)
    # "/rooms/" + r["id"]  ->  "/rooms/" + str(r["id"])
    text, n = re.subn(r'(" \+ )(\w+(?:\["\w+"\]|\[\d+\])*\["id"\])', r"\1str(\2)", text)
    assert n, task
    return text.replace("\n\n\n", UNKNOWN + "\n\n", 1)


def main() -> None:
    tasks = Path("/srv/any-id-tasks")
    shutil.rmtree(tasks, ignore_errors=True)
    original = c.TASKS
    shutil.copytree(original / "_shared", tasks / "_shared")
    for t in c.TASK_NAMES:
        (tasks / t / "hidden_tests").mkdir(parents=True)
        for f in (original / t / "hidden_tests").glob("*.py"):
            (tasks / t / "hidden_tests" / f.name).write_text(adapt(t, f.read_text()))
    c.TASKS = tasks
    for name in sys.argv[1:]:
        out = c.RUNS / name / "any-id.json"
        done = json.loads(out.read_text()) if out.exists() else {}
        for path in sorted((c.RUNS / name).glob("*/run.json")):
            r = json.loads(path.read_text())
            if r["run_id"] in done or "hidden_score" not in r or r["task"] not in c.TASK_NAMES:
                continue
            root = c.WORK / f"anyid-{r['run_id']}"
            score.clone(c.WORK / r["run_id"] / "app", root)
            tests = score.hidden(root, r["task"])
            shutil.rmtree(root)
            failed = [k for k, ok in tests.items() if not ok]
            done[r["run_id"]] = {"hidden_score": sum(tests.values()) / len(tests),
                                 "working": not failed, "failed": failed}
            out.write_text(json.dumps(done, indent=1, sort_keys=True) + "\n")
            print(f"{r['run_id']}: {r['hidden_score']:.3f} -> {done[r['run_id']]['hidden_score']:.3f} {failed}",
                  flush=True)


if __name__ == "__main__":
    main()

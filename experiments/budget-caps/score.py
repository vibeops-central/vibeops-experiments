"""Score one run: the agent's gradflo/ folder against the tests that came with the real fix.

    GRADFLO=<a clone of nlauchande/gradflo> python score.py <task> <workspace> [--python /path/to/python]

The tests are tests/ exactly as committed with the fix, so nothing here was written for the
trial. A run passes when the whole of tests/test_tools_server.py passes: the test the fix
added, and every test that passed before it. One test is left out,
test_a_real_mcp_client_can_use_it, because it needs a second Python with the mcp package and
fails on the trial machine with the real fix too. Prints one line of JSON.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def score(task: str, workspace: Path, python: str) -> dict:
    fix = json.loads((HERE / "tasks.json").read_text())[task]
    repo = os.environ["GRADFLO"]
    with tempfile.TemporaryDirectory(prefix="score-") as tmp:
        archive = subprocess.run(["git", "-C", repo, "archive", fix["fix"]],
                                 capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", tmp], input=archive, check=True)
        shutil.rmtree(Path(tmp) / "gradflo")
        shutil.copytree(workspace / "gradflo", Path(tmp) / "gradflo",
                        ignore=shutil.ignore_patterns("__pycache__"))
        try:
            done = subprocess.run(
                [python, "-m", "pytest", "tests/test_tools_server.py", "-q", "-p", "no:cacheprovider",
                 "-rfE", "--tb=no", "--deselect",
                 "tests/test_tools_server.py::test_a_real_mcp_client_can_use_it"],
                cwd=tmp, capture_output=True, text=True, timeout=900,
                env={**os.environ, "PYTHONPATH": tmp})
            out = done.stdout + done.stderr
        except subprocess.TimeoutExpired:
            out = "timed out"
    failed = sorted(set(re.findall(r"^(?:FAILED|ERROR) \S+::(\w+)", out, re.M)))
    counts = {k: int(n) for n, k in re.findall(r"(\d+) (passed|failed|error|skipped)", out)}
    return {"task": task, "passed": bool(counts.get("passed")) and not failed
            and not counts.get("failed") and not counts.get("error"),
            "target_passed": bool(counts.get("passed")) and not set(fix["tests"]) & set(failed),
            "counts": counts, "failed": failed}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("task")
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--python", default=sys.executable)
    args = parser.parse_args()
    print(json.dumps(score(args.task, args.workspace, args.python)))

"""The VibeOps checks: what AGENTS.md tells the agent to verify, run for real.

They see only the candidate's own workspace. They never use the hidden tests.
"""
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import sandbox

BASELINE_RUFF = 13  # errors the pinned application already has


def changed_files(app: Path) -> dict[str, str]:
    """path -> git status letter (A, M, D) against the initial commit."""
    git = ["git", "-c", f"safe.directory={app}", "-C", str(app)]
    first = subprocess.run([*git, "rev-list", "--max-parents=0", "HEAD"], capture_output=True,
                           text=True, check=True).stdout.split()[0]
    subprocess.run([*git, "add", "-A", "-N"], check=True)
    out = subprocess.run([*git, "diff", "--name-status", "--no-renames", first],
                         capture_output=True, text=True, check=True).stdout
    return {line.split("\t")[1]: line[0] for line in out.splitlines()}


def own_tests(root: Path, extra: list[str] = (), env=None, timeout=300) -> dict:
    """Run the workspace's own test suite."""
    report = root / "tmp/own.xml"
    report.unlink(missing_ok=True)
    code, out, secs = sandbox.run(
        root, ["python", "-m", "pytest", "-q", "--tb=short", "-p", "no:cacheprovider",
               "--junitxml=/work/tmp/own.xml", *extra], env=env, timeout=timeout)
    res = {"exit": code, "passed": [], "failed": [], "output": out, "seconds": round(secs, 1)}
    if report.exists():
        for case in ET.parse(report).getroot().iter("testcase"):
            name = f"{case.get('classname')}::{case.get('name')}"
            bad = case.find("failure") is not None or case.find("error") is not None
            if bad:
                res["failed"].append(name)
            elif case.find("skipped") is None:
                res["passed"].append(name)
    return res


def check(root: Path) -> tuple[bool, str, dict]:
    app = root / "app"
    changed = changed_files(app)
    problems, results = [], {}

    def record(name, ok, detail=""):
        results[name] = bool(ok)
        if not ok:
            problems.append(f"### {name}: FAILED\n{detail.strip()[-3000:]}")

    specs = [f for f, s in changed.items()
             if s == "A" and re.fullmatch(r"specs/.+\.md", f)]
    features = [f for f, s in changed.items()
                if s == "A" and re.fullmatch(r"tests/bdd/features/.+\.feature", f)]
    record("Spec exists in specs/", specs, "No new specs/<feature>.md was added.")
    record("Gherkin scenarios exist", features,
           "No new tests/bdd/features/<feature>.feature was added.")
    gone = [f for f, s in changed.items() if s == "D" and f.startswith("tests/")]
    record("No existing tests deleted", not gone, "Deleted: " + ", ".join(gone))

    # SQLAlchemy runs async database calls in greenlets; without this setting coverage misses the
    # lines after them and reports far too little.
    (root / "tmp/coverage.ini").write_text("[run]\nconcurrency = thread,greenlet\n")
    tests = own_tests(root, ["--cov=src/services", "--cov-report=term-missing",
                             "--cov-config=/work/tmp/coverage.ini"])
    record("Tests pass", tests["exit"] == 0,
           tests["output"] if tests["exit"] is not None else "pytest timed out")

    # Every scenario must be bound to a step file, or pytest-bdd silently ignores it.
    scenarios = [m.strip() for f in features for m in re.findall(
        r"^\s*(?:Scenario(?: Outline)?|Example):\s*(.+)$", (app / f).read_text(), re.M)]
    # pytest-bdd drops punctuation from test names, so compare letters and digits only.
    slug = lambda s: re.sub(r"[\W_]", "", s.lower())  # noqa: E731
    ran = [slug(n.split("::")[-1]) for n in tests["passed"] + tests["failed"] if "bdd" in n]
    unbound = [s for s in scenarios if not any(slug(s) in r for r in ran)]
    record("Every scenario has a running test", not unbound,
           "Scenarios with no running test: " + "; ".join(unbound[:20]))

    total = re.search(r"^TOTAL\s.*?(\d+)%", tests["output"], re.M)
    record("Service layer coverage is at least 80%", total and int(total[1]) >= 80,
           f"Coverage of src/services: {total[1] + '%' if total else 'not measured'}")

    code, out, _ = sandbox.run(root, ["ruff", "check", "--no-cache", ".",
                                      "--output-format=concise"], timeout=120)
    lines = [x for x in out.splitlines() if re.match(r"\S+:\d+:\d+:", x)]
    fresh = [x for x in lines if x.split(":")[0] in changed]
    record("Ruff finds no new problems", len(lines) <= BASELINE_RUFF and code in (0, 1),
           "\n".join(fresh or lines or [out]))
    code, out, _ = sandbox.run(root, ["mypy", "--cache-dir=/work/tmp/mypy", "src/"], timeout=300)
    record("mypy passes", code == 0, out)
    return not problems, "\n\n".join(problems), results

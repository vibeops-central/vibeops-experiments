"""Score a finished workspace: hidden tests, the agent's own tests, and planted bugs."""
import ast
import random
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

import config as c
import gates
import sandbox

HIDDEN_ENV = {
    "DATABASE_URL": "sqlite+aiosqlite:////work/tmp/hidden.db", "REDIS_URL": "redis://localhost",
    "SECRET_KEY": "hidden-tests-secret-key-that-is-long-enough", "FAST": "1",
}
FAST_BCRYPT = """import bcrypt
_g = bcrypt.gensalt
bcrypt.gensalt = lambda rounds=4, prefix=b"2b": _g(4, prefix)
"""


def clone(src_app: Path, root: Path) -> None:
    """A private copy of a workspace to score in."""
    shutil.rmtree(root, ignore_errors=True)
    sandbox.make_run_folder(root)
    shutil.copytree(src_app, root / "app", dirs_exist_ok=True, symlinks=True,
                    ignore=shutil.ignore_patterns("__pycache__", ".git", "*.db", ".mypy_cache"))


def hidden(root: Path, task: str) -> dict[str, bool]:
    """test function -> passed. A parametrised test passes only if all its cases do."""
    expected = {node.name for f in (c.TASKS / task / "hidden_tests").glob("*.py")
                for node in ast.parse(f.read_text()).body
                if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")}
    folder = root / "app/_hidden"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir()
    for f in [*(c.TASKS / "_shared").glob("*.py"), *(c.TASKS / task / "hidden_tests").glob("*.py")]:
        shutil.copy(f, folder)
    for f in (root / "tmp").glob("hidden.*"):
        f.unlink()
    sandbox.give_to_candidate(root)
    _, out, _ = sandbox.run(
        root, ["python", "-m", "pytest", "-q", "--tb=line", "-p", "no:cacheprovider",
               "-c", "/dev/null", "--rootdir=/work/app", "-o", "asyncio_mode=auto",
               "--junitxml=/work/tmp/hidden.xml", "_hidden"], env=HIDDEN_ENV, timeout=240)
    (root / "tmp/hidden.log").write_text(out)
    result = dict.fromkeys(sorted(expected), False)
    report = root / "tmp/hidden.xml"
    if report.exists():
        seen: dict[str, list[bool]] = {}
        for case in ET.parse(report).getroot().iter("testcase"):
            ok = all(case.find(k) is None for k in ("failure", "error", "skipped"))
            seen.setdefault(case.get("name").split("[")[0], []).append(ok)
        result.update({k: all(v) for k, v in seen.items() if k in expected})
    shutil.rmtree(folder)
    return result


SWAP = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq,
        ast.NotEq: ast.Eq, ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot,
        ast.IsNot: ast.Is, ast.Add: ast.Sub, ast.Sub: ast.Add, ast.And: ast.Or, ast.Or: ast.And}
DROP_CALLS = {"lower", "strip", "upper", "desc", "casefold", "astimezone", "where", "order_by"}


def edits(tree: ast.AST) -> list[tuple[str, int]]:
    """All places a small bug can be planted, as (kind, index of the node in ast.walk order)."""
    found = []
    for i, n in enumerate(ast.walk(tree)):
        if isinstance(n, ast.Compare) and type(n.ops[0]) in SWAP:
            found.append(("compare", i))
        elif isinstance(n, ast.BinOp) and type(n.op) in SWAP:
            found.append(("arithmetic", i))
        elif isinstance(n, ast.BoolOp):
            found.append(("and/or", i))
        elif isinstance(n, ast.If) and all(isinstance(b, ast.Raise) for b in n.body):
            found.append(("skip a check", i))
        elif isinstance(n, ast.Constant) and type(n.value) is int and 0 <= n.value <= 10_000:
            found.append(("off by one", i))
        elif (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
              and n.func.attr in DROP_CALLS):
            found.append(("drop a step", i))
    return found


def plant(source: str, kind: str, index: int) -> tuple[str, int, str]:
    """Returns (new source, line, description)."""
    tree = ast.parse(source)
    node = list(ast.walk(tree))[index]
    before = ast.unparse(node).splitlines()[0]
    if kind == "compare":
        node.ops[0] = SWAP[type(node.ops[0])]()
    elif kind in ("arithmetic", "and/or"):
        node.op = SWAP[type(node.op)]()
    elif kind == "skip a check":
        node.test = ast.Constant(False)
    elif kind == "off by one":
        node.value += 1
    else:
        target = node.func.value

        class Replace(ast.NodeTransformer):
            def visit(self, n):
                return target if n is node else super().generic_visit(n)

        tree = Replace().visit(tree)
        after = ast.unparse(target).splitlines()[0]
        return ast.unparse(ast.fix_missing_locations(tree)), node.lineno, f"{before} -> {after}"
    after = ast.unparse(node).splitlines()[0]
    return ast.unparse(ast.fix_missing_locations(tree)), node.lineno, f"{before} -> {after}"


def planted_bugs(app: Path, root: Path, task: str, base_hidden: dict[str, bool],
                 seed: str, want=c.PLANTED_BUGS, tries=40) -> list[dict]:
    """Plant bugs one at a time in the files the agent wrote or changed under src/.

    A bug counts only if it is real: it must break at least one hidden test that passed before,
    and at most a quarter of them (so the app still basically works). Then the agent's own tests
    run: the bug is caught if a test that passed before now fails.
    """
    files = [f for f, s in gates.changed_files(app).items()
             if s in "AM" and f.startswith("src/") and f.endswith(".py")]
    spots = []
    for f in sorted(files):
        try:
            spots += [(f, k, i) for k, i in edits(ast.parse((app / f).read_text()))]
        except SyntaxError:
            continue
    random.Random(seed).shuffle(spots)
    clone(app, root)
    good = {k for k, v in base_hidden.items() if v}
    (root / "tmp/fastbcrypt.py").write_text(FAST_BCRYPT)
    own_env = {"PYTHONPATH": "/work/tmp"}
    sandbox.give_to_candidate(root)
    base_own = set(gates.own_tests(root, ["-p", "fastbcrypt"], own_env)["passed"])
    bugs = []
    for f, kind, index in spots[:tries]:
        if len(bugs) == want:
            break
        path = root / "app" / f
        original = (app / f).read_text()
        source, line, what = plant(original, kind, index)
        path.write_text(source)
        after = hidden(root, task)
        broken = sorted(k for k in good if not after[k])
        if 1 <= len(broken) <= max(1, len(good) // 4):
            res = gates.own_tests(root, ["-p", "fastbcrypt"], own_env)
            caught = sorted(base_own - set(res["passed"]))
            bugs.append({"file": f, "line": line, "kind": kind, "change": what[:200],
                         "breaks_hidden": broken, "caught": bool(caught),
                         "caught_by": caught[:5]})
        path.write_text(original)
    return bugs

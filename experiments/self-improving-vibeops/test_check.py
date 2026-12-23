"""python test_check.py: the check of change 2 passes a good file and catches each way to miss."""
import importlib.util
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("check", HERE / "rules/v2/check.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

for task in ("bookmarks_v2", "rooms_v2", "expenses_v2"):
    request = (HERE.parent / "haiku-vs-sonnet/tasks" / task / "task.md").read_text()
    parts = m.sentences(request)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "tmp").mkdir()
        (root / "app/specs").mkdir(parents=True)
        (root / "tmp/own.xml").write_text(
            '<testsuites><testsuite><testcase name="test_a_b[x-1]"/><testcase name="test_a_user_saves_it"/>'
            '<testcase name="test_bad"><failure/></testcase></testsuite></testsuites>')
        path = root / "app/specs/thing-request.md"
        good = [f"> {s}\n- `tests/x.py::test_a_b`\n- Scenario: A user saves it" for s in parts]

        def problems(blocks):
            path.write_text("# Links\n\n" + "\n\n".join(blocks))
            return m.check(root, request)[1]

        assert "No specs" in m.check(root, request)[1]
        assert problems(good) == "", problems(good)
        assert problems([*good[:-1], f"> {parts[-1]}\n- no rule: only an introduction"]) == ""
        assert "1 of" in problems(good[1:])
        assert "1 of" in problems([*good[1:], f"> {parts[0]}"])
        assert "no test of this name" in problems([*good[1:], f"> {parts[0]}\n- test_bad"])
        assert "several sentences" in problems(["> " + "\n> ".join(parts) + "\n- test_a_b"])
        print(task, len(parts), "sentences: ok")

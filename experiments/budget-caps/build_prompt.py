"""Print the exact prompt of one run: build_prompt.py <task> <workspace> [<cap to announce>]."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
task, workspace = sys.argv[1], sys.argv[2]
budget = (HERE / "announced.md").read_text().format(cap=sys.argv[3]) if len(sys.argv) > 3 else ""
print(HERE.joinpath("prompt.md").read_text().format(
    workspace=workspace, task=(HERE / "tasks" / f"{task}.md").read_text(), budget=budget), end="")

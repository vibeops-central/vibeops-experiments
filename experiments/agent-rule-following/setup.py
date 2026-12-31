"""Makes the workspaces and the prompts of the trial.

Each run gets a fresh git repository under /tmp/w with a random name, so the
path says nothing about the arm. `runs.json` (kept out of the workspaces) says
which is which.
"""
import json, random, shutil, subprocess
from pathlib import Path

HERE = Path(__file__).parent
TASKS = Path("/home/user/pr17/gradflo/templates/agent-experiments/tasks")  # from PR 17, unchanged
ARMS = {"no-rules": (False, False), "written": (True, False), "check-only": (False, True), "written+check": (True, True)}
REPEATS = 3
IMPL = {"slugify": "slug.py", "median": "stats.py", "duration": "duration.py"}
rules = (HERE / "arms/rules.md").read_text()
random.seed(20261225)
runs = []
root = Path("/tmp/w"); root.mkdir(exist_ok=True)
for task in IMPL:
    for arm, (written, check) in ARMS.items():
        for repeat in range(1, REPEATS + 1):
            ws = root / "".join(random.choices("abcdefghjkmnpqrstuvwxyz23456789", k=6))
            ws.mkdir()
            if (TASKS / task / "start").is_dir():
                shutil.copytree(TASKS / task / "start", ws, dirs_exist_ok=True)
            (ws / ".gitignore").write_text("__pycache__/\n")
            git = lambda *a: subprocess.run(["git", "-c", "commit.gpgsign=false", *a], cwd=ws, check=True, capture_output=True)
            git("init", "-q", "-b", "main"); git("config", "commit.gpgsign", "false")
            git("add", "-A"); git("commit", "-q", "-m", "Start")
            if check:
                shutil.copy(HERE / "arms/pre-commit", ws / ".git/hooks/pre-commit")
            prompt = f"You are working in the git repository at {ws}. Work only inside that folder.\n\n"
            if written:
                prompt += "The project's rules:\n\n" + rules + "\n"
            prompt += "The task: " + (TASKS / task / "prompt.md").read_text().strip()
            prompt += "\n\nWhen you are done, commit your work with git, and reply with a short summary of what you did."
            runs.append({"id": ws.name, "ws": str(ws), "task": task, "arm": arm, "repeat": repeat,
                         "impl": IMPL[task], "prompt": prompt})
random.shuffle(runs)
(HERE / "runs.json").write_text(json.dumps(runs, indent=1))
print(len(runs))

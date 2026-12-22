"""Build a candidate's fresh workspace from the pinned template commits."""
import shutil
import subprocess
from pathlib import Path

import config as c

CHECKOUTS = c.WORK.parent / "template-checkouts"


def checkout(commit: str) -> Path:
    path = CHECKOUTS / commit
    if not path.exists():
        CHECKOUTS.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "-q", c.TEMPLATE_REPO, str(path)], check=True)
        subprocess.run(["git", "-C", str(path), "checkout", "-q", commit], check=True)
    return path


def copy(src: Path, names: list[str], dst: Path) -> None:
    for name in names:
        a, b = src / name, dst / name
        b.parent.mkdir(parents=True, exist_ok=True)
        if a.is_dir():
            shutil.copytree(a, b, dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy(a, b, follow_symlinks=False)


def build(app: Path, vibeops: bool) -> None:
    app.mkdir(parents=True, exist_ok=True)
    copy(checkout(c.APP_COMMIT), c.APP_FILES, app)
    if vibeops:
        copy(checkout(c.APP_COMMIT), c.VIBEOPS_APP_FILES, app)
        copy(checkout(c.VIBEOPS_COMMIT), c.VIBEOPS_FILES, app)
    git = ["git", "-C", str(app), "-c", "user.name=dev", "-c", "user.email=dev@example.com"]
    subprocess.run([*git, "init", "-q", "-b", "main"], check=True)
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "Initial commit"], check=True)

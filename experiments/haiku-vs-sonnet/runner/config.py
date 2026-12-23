"""Everything that is held fixed across runs. Changing a value here changes the experiment."""
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
TASKS = EXP / "tasks"
PROMPTS = EXP / "prompts"
RUNS = EXP / "runs"

TEMPLATE_REPO = "https://github.com/vibeops-central/fastapi-vibeops-template"
APP_COMMIT = "47d1c29"  # branch CLAUDE_AGENT: the only layered application in the template repo
VIBEOPS_COMMIT = "713f4ed"  # main: the current AGENTS.md and skills

MODELS = {"haiku": "claude-haiku-5-5", "sonnet": "claude-sonnet-5-6"}
EFFORT = "medium"  # the default of both models, set explicitly
CLAUDE = "/opt/candidate-claude/bin/claude"  # a frozen copy, so it can't update half-way
CLAUDE_VERSION = "2.1.357"  # the trials used 2.1.356
TOOLS = "Bash,Read,Edit,Write,Glob,Grep,Skill"

# Same application files in every arm; the VibeOps files are added in the VibeOps arms only.
APP_FILES = ["src", "alembic", "alembic.ini", "conftest.py", "pyproject.toml", "uv.lock",
             ".env.example", ".gitignore", "tests/__init__.py", "tests/conftest.py",
             "tests/unit", "tests/integration"]
VIBEOPS_APP_FILES = ["specs", "tests/bdd", "Makefile"]  # from APP_COMMIT
VIBEOPS_FILES = ["AGENTS.md", "CLAUDE.md", ".claude/skills", "skills"]  # from VIBEOPS_COMMIT

ARMS = {
    1: {"name": "haiku alone", "model": "haiku", "vibeops": False, "topup": False},
    2: {"name": "sonnet alone", "model": "sonnet", "vibeops": False, "topup": False},
    3: {"name": "haiku + VibeOps", "model": "haiku", "vibeops": True, "topup": False},
    4: {"name": "haiku, same money", "model": "haiku", "vibeops": False, "topup": True},
    5: {"name": "sonnet + VibeOps", "model": "sonnet", "vibeops": True, "topup": False},
}
TASK_NAMES = ["bookmarks_v2", "rooms_v2", "expenses_v2"]
FIRST_TASKS = ["bookmarks", "rooms", "expenses"]  # used in 001-trial only: no gap

GATE_ROUNDS = 3  # times failing checks are sent back in the VibeOps arms
TOPUP_ROUNDS = 60  # most neutral "check your work" messages in arm 4
TURN_TIMEOUT = 2400  # seconds for one message to a candidate
RUN_TIMEOUT = 5400  # seconds for all of a candidate's messages
TOPUP_TIMEOUT = 7200  # the same for arm 4, whose many short checks take longer
TOPUP_LAST_START = 6000  # arm 4 starts no new message after this
RUN_BUDGET = {"haiku": 1.50, "sonnet": 2.50}  # USD at list price; a runaway stop
PLANTED_BUGS = 5

# USD per million tokens at list price (cached 2026-12-10). Cache writes: 1.25x (5 min) and 2x
# (1 hour) the input price. Haiku 5.5 costs 5x as much for requests with prompts over 100K tokens.
PRICES = {
    "claude-haiku-5-5": {"in": 0.10, "out": 0.50, "read": 0.01},
    "claude-sonnet-5-6": {"in": 2.00, "out": 10.00, "read": 0.10},
}
HAIKU_LONG = {"in": 0.50, "out": 2.50, "read": 0.05}
HAIKU_LONG_OVER = 100_000

WORK = Path("/srv/candidates")  # host folder; each sandbox sees only its own subfolder
TOOLCHAIN = Path("/opt/candidate-toolchain")

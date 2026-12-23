New feature: {feature}

---

Working notes, the same for every feature:

- The whole feature is wanted in this repository, including an Alembic migration and automated tests for it. Follow this project's own process to get there. Where the process says to wait for approval, stop: the answer comes in the next message.
- The app must work both on a database built with `alembic upgrade head` and on one built from the SQLAlchemy models, on SQLite (as the test suite uses) as well as PostgreSQL. There is no PostgreSQL server here; checking on SQLite is enough to call the feature done.
- Do not change how the existing endpoints behave.
- Every dependency you need is already installed. There is no network access, so do not add packages. `pytest`, `ruff`, `mypy` and `alembic` are on the PATH.
- Requirements questions will not be answered. If something is not specified, choose a sensible behaviour.
- When you stop after building the feature, end your last message with exactly one line: `STATUS: DONE` if it is complete and working, or `STATUS: NOT DONE` if it is not.

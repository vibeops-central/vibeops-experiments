# haiku-vs-sonnet runner

A [gradflo](https://github.com/nlauchande/gradflo) project that runs, scores and tracks the candidates.
The plan is in [`../README.md`](../README.md).

| File | What it does |
|---|---|
| `config.py` | Everything held fixed: versions, arms, limits, prices |
| `workspace.py` | Builds a fresh workspace from the pinned template commits |
| `sandbox.py` | Isolation: commands run as an unprivileged user with no network |
| `run.py` | Talks to the candidates, enforces the money cap, saves the evidence |
| `gates.py` | The VibeOps checks (arms 3 and 5) |
| `score.py` | Hidden tests and planted bugs |
| `validate.py` | Shows that the hidden tests accept a good solution and reject broken ones |
| `track.py` | MLflow tracking, and scrubbing of what is committed |

```bash
uv run python validate.py        # no model, about 3 minutes
uv run python run.py trial       # needs root, Linux namespaces and a signed-in Claude Code
uv run gradflo start             # browse the runs in MLflow
```

The MLflow database stays in `.gradflo/`, which is not committed. `../runs/` holds the exported records.

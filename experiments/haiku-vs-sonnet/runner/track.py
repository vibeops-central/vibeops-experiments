"""MLflow tracking, and the scrubbed files that are committed to the repository."""
import json
import os
import re
import threading
from pathlib import Path

import config as c

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
LOCK = threading.Lock()
SECRETS = [
    (re.compile(r"sk-ant-[\w-]+"), "[removed]"),
    # throwaway tokens that a candidate's own tests print
    (re.compile(r"eyJ[A-Za-z0-9_-]{20,}(\.[\w-]+)*\.?"), "[test token]"),
    (re.compile(r"\b(?:gh[pousr]|github_pat)_\w{20,}"), "[removed]"),
    (re.compile(r"\beyJ[\w-]{10,}\.[\w-]{10,}\.[\w-]{5,}"), "[jwt]"),
]


def clean(value):
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if isinstance(value, list):
        return [clean(v) for v in value]
    if isinstance(value, str):
        for pattern, new in SECRETS:
            value = pattern.sub(new, value)
    return value


def write_transcript(src: Path, dst: Path) -> None:
    """What was said and done. Ids, account details, signatures and usage metadata are left out."""
    rows = []
    for line in src.read_text().splitlines():
        e = json.loads(line)
        if e["type"] == "runner_message":
            rows.append({"from": "runner", "kind": e["kind"], "text": e["text"]})
        elif e["type"] in ("assistant", "user") and isinstance(e["message"].get("content"), list):
            for b in e["message"]["content"]:
                if b["type"] == "text":
                    rows.append({"from": e["type"], "text": b["text"]})
                elif b["type"] == "tool_use":
                    rows.append({"from": "assistant", "tool": b["name"], "input": b["input"]})
                elif b["type"] == "tool_result":
                    t = b.get("content")
                    if isinstance(t, list):
                        t = "\n".join(x.get("text", "") for x in t)
                    t = t or ""
                    rows.append({"from": "tool", "error": bool(b.get("is_error")),
                                 "text": t if len(t) < 3000 else t[:1500] + "\n[...]\n" + t[-1500:]})
    dst.write_text("".join(json.dumps(clean(r), ensure_ascii=False) + "\n" for r in rows))


def log(rec: dict, out: Path) -> None:
    """One MLflow run per candidate, in the database that `uv run gradflo start` opens."""
    with LOCK:
        import mlflow

        state = c.HERE / ".gradflo"
        state.mkdir(exist_ok=True)
        mlflow.set_tracking_uri(f"sqlite:///{state / 'mlflow.db'}")
        name = f"haiku-vs-sonnet/{out.name}"
        if mlflow.get_experiment_by_name(name) is None:
            mlflow.create_experiment(name, artifact_location=(state / "artifacts" / out.name).as_uri())
        mlflow.set_experiment(name)
        with mlflow.start_run(run_name=rec["run_id"]):
            keys = ("arm", "arm_name", "task", "model", "effort", "claude_code", "app_commit",
                    "vibeops_commit", "exit_state", "said")
            mlflow.log_params({k: rec.get(k) for k in keys})
            metrics = {k: rec[k] for k in ("hidden_score", "working", "said_done", "attempts",
                                           "cost_usd", "agent_seconds", "bugs_planted",
                                           "bugs_caught") if k in rec}
            metrics |= {f"tokens_{k}": v for k, v in rec["tokens"].items()}
            if "own_tests" in rec:
                metrics |= {f"own_tests_{k}": v for k, v in rec["own_tests"].items()}
            mlflow.log_metrics({k: float(v) for k, v in metrics.items()})
            mlflow.log_artifacts(str(out / rec["run_id"]))

"""Tries MLflow's paired comparison and its datasets-from-traces on real runs.

The runs are in `runs/`: 36 workspaces left behind by Claude Haiku on three
small coding tasks, as three arms of four repeats each. `plain` and
`plain-again` got the same instructions (an A/A pair). `guided` was also told
to follow `tasks/guidance.md`. See README.md for how they were made.

    python trial.py --pr17 <folder of the agent-experiments template>

Everything goes to a new MLflow store in a temporary folder, and what is
printed is the evidence kept in `output/`. `--pr17` is optional: with it, the
permutation test from pull request 17 (`compare.py`) runs on the same rows.
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
import subprocess
import sys
import tempfile
import warnings
from pathlib import Path

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
os.environ.setdefault("MLFLOW_ENABLE_ASYNC_TRACE_LOGGING", "false")

import mlflow
import numpy as np
import pandas as pd
from mlflow.entities import AssessmentSource, SpanType

HERE = Path(__file__).parent
ARMS = ["plain", "plain-again", "guided"]
MEASURES = ["score", "passed", "wrote_tests", "tokens", "tool_uses", "seconds"]
CODE = AssessmentSource(source_type="CODE", source_id="trial.py")
pd.set_option("display.width", 250, "display.max_columns", 40, "display.max_colwidth", 60)


def say(title: str) -> None:
    print(f"\n{'=' * 100}\n{title}\n{'=' * 100}", flush=True)


def hidden_tests(task: str, workspace: Path) -> dict:
    """Run the task's hidden tests on a workspace."""
    done = subprocess.run([sys.executable, str(HERE / "tasks" / task / "score.py"), str(workspace)],
                          capture_output=True, text=True, timeout=120)
    return json.loads(done.stdout.strip().splitlines()[-1])


def files_of(workspace: Path) -> dict[str, str]:
    return {p.name: p.read_text(encoding="utf-8") for p in sorted(workspace.iterdir())
            if p.is_file() and p.name != "CLAUDE.md"}


def read_runs() -> pd.DataFrame:
    """One row per run: what was asked, what Haiku left, and how it scored."""
    plan = pd.DataFrame(json.loads((HERE / "runs/plan.json").read_text()))
    usage = pd.read_csv(HERE / "runs/usage.csv")
    runs = plan.merge(usage, on="id", validate="one_to_one")
    rows = []
    for run in runs.to_dict("records"):
        workspace = HERE / run["workspace"]
        result = hidden_tests(run["task"], workspace)
        files = files_of(workspace)
        rows.append({
            "id": run["id"], "arm": run["arm"], "task": run["task"], "repeat": run["repeat"],
            "score": result["score"], "passed": result["score"] >= 1.0,
            "wrote_tests": any(name.startswith("test_") for name in files),
            "tokens": run["subagent_tokens"], "tool_uses": run["tool_uses"],
            "seconds": run["duration_ms"] / 1000, "files": files,
            "failed_checks": [k for k, ok in result["checks"].items() if not ok],
        })
    return pd.DataFrame(rows).sort_values(["arm", "task", "repeat"]).reset_index(drop=True)


def log_traces(runs: pd.DataFrame, experiment: str, *, repeat_in_inputs: bool) -> dict[str, list]:
    """One trace per run, with what was measured as feedback. Returns them by arm."""
    experiment_id = mlflow.set_experiment(experiment).experiment_id
    for run in runs.to_dict("records"):
        inputs = {"task": run["task"]}
        if repeat_in_inputs:
            inputs["repeat"] = run["repeat"]
        span = mlflow.start_span_no_context(
            f"{run['arm']} / {run['task']}", span_type=SpanType.AGENT, inputs=inputs,
            tags={"arm": run["arm"], "task": run["task"], "run": run["id"]})
        span.set_outputs({"files": run["files"]})
        span.end()
        for name in MEASURES:
            value = run[name]
            mlflow.log_feedback(trace_id=span.trace_id, name=name, source=CODE,
                                value=bool(value) if isinstance(value, (bool, np.bool_)) else float(value))
    by_arm: dict[str, list] = {arm: [] for arm in ARMS}
    for trace in mlflow.search_traces(locations=[experiment_id], return_type="list", max_results=500):
        by_arm[trace.info.tags["arm"]].append(trace)
    return by_arm


def recorded(name: str):
    """A scorer that hands back a value already on the trace."""
    @mlflow.genai.scorer(name=name)
    def scorer(trace):
        return next(a.value for a in trace.info.assessments if a.name == name)
    return scorer


def evaluation_runs(by_arm: dict[str, list], label: str) -> dict[str, str]:
    made = {}
    for arm, traces in by_arm.items():
        with mlflow.start_run(run_name=f"{label}: {arm}"):
            made[arm] = mlflow.genai.evaluate(
                data=traces, scorers=[recorded(name) for name in MEASURES]).run_id
    return made


COLUMNS = ["status", "n_paired", "method", "baseline_mean", "candidate_mean", "diff", "ci_low",
           "ci_high", "p_value", "t_test_p_value", "effect_size", "ties", "n_nonzero"]


def mlflow_compare(candidate: str, baseline: str, ids: dict[str, str], **options):
    result = mlflow.genai.compare_evaluations(
        candidate_run_id=ids[candidate], baseline_run_id=ids[baseline], **options)
    table = result.summary().set_index("scorer").reindex(MEASURES)
    print(f"\n{candidate} (candidate) against {baseline} (baseline)")
    print(f"unpaired rows: {len(result.unpaired_baseline_trace_ids)} of the baseline, "
          f"{len(result.unpaired_candidate_trace_ids)} of the candidate")
    print(table[[c for c in COLUMNS if c in table]].round(4).to_string())
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pr17", type=Path, default=None,
                        help="the agent-experiments template folder of pull request 17")
    args = parser.parse_args()
    store = Path(tempfile.mkdtemp(prefix="mlflow-trial-"))
    mlflow.set_tracking_uri(f"sqlite:///{store / 'mlflow.db'}")

    say("0. Versions")
    import scipy
    print(f"python {sys.version.split()[0]}, mlflow {mlflow.__version__}, scipy {scipy.__version__}")

    say("1. The real runs: 36 workspaces left by Claude Haiku, scored by the hidden tests")
    runs = read_runs()
    runs.drop(columns=["files"]).to_csv(HERE / "output/runs.csv", index=False)
    print(runs.groupby("arm")[MEASURES].mean().reindex(ARMS).round(3).to_string())
    print("\nSpread between repeats of the same arm and task (standard deviation):")
    print(runs.groupby(["arm", "task"])[["tokens", "tool_uses", "seconds"]].std()
          .groupby("arm").mean().reindex(ARMS).round(2).to_string())
    failed = runs[~runs["passed"]]
    print(f"\nRuns that did not pass the hidden tests: {len(failed)} of {len(runs)}")
    if len(failed):
        print(failed[["id", "arm", "task", "repeat", "score", "failed_checks"]].to_string(index=False))

    say("2. mlflow.genai.compare_evaluations, with the repeat number as an input (as PR 17 logs traces)")
    by_arm = log_traces(runs, "trial-with-repeat", repeat_in_inputs=True)
    ids = evaluation_runs(by_arm, "with repeat")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        a_a = mlflow_compare("plain-again", "plain", ids)
        guided = mlflow_compare("guided", "plain", ids, log_results=True,
                                greater_is_better={"tokens": False, "tool_uses": False, "seconds": False})

    say("2b. assert_improved, the check meant for CI")
    for name, result, scorers in (("guided against plain", guided, ["wrote_tests"]),
                                  ("guided against plain", guided, ["score"]),
                                  ("guided against plain", guided, ["tokens"]),
                                  ("plain-again against plain", a_a, ["score", "tokens"])):
        try:
            result.assert_improved(scorers=scorers)
            print(f"{name}, {scorers}: passed")
        except AssertionError as error:
            print(f"{name}, {scorers}: AssertionError: {str(error)[:300]}")

    say("2c. What the comparison logged to the candidate's MLflow run (log_results=True)")
    logged = mlflow.get_run(ids["guided"]).data.metrics
    for key in sorted(k for k in logged if k.startswith("compare/") and "/tokens/" in k):
        print(f"{key} = {logged[key]:.4f}")
    print(f"... {sum(k.startswith('compare/') for k in logged)} compare/ metrics in all")

    say("3. The same traces without the repeat number: repeats of a task share their inputs")
    by_arm_plain_inputs = log_traces(runs, "trial-without-repeat", repeat_in_inputs=False)
    ids_plain_inputs = evaluation_runs(by_arm_plain_inputs, "without repeat")
    mlflow_compare("guided", "plain", ids_plain_inputs)

    say("4. Does the pairing matter? Repeat numbers are arbitrary, so renumber the candidate's")
    # MLflow pairs repeat 1 with repeat 1. Any other numbering of the same runs
    # is as valid, so run MLflow's own statistics on every renumbering of the
    # guided arm. (`_compare_paired_values` is what compare_evaluations calls.)
    from mlflow.genai.evaluation.comparison.paired_comparison import _compare_paired_values
    import logging
    logging.getLogger("mlflow").setLevel(logging.ERROR)
    tasks = sorted(runs["task"].unique())
    orders = list(itertools.permutations(range(4)))
    rng = np.random.default_rng(0)
    for candidate, baseline in (("guided", "plain"), ("plain-again", "plain")):
        for measure in ("tokens", "seconds", "tool_uses"):
            base = [runs[(runs.arm == baseline) & (runs.task == t)].sort_values("repeat")[measure].to_numpy(float)
                    for t in tasks]
            cand = [runs[(runs.arm == candidate) & (runs.task == t)].sort_values("repeat")[measure].to_numpy(float)
                    for t in tasks]
            found = []
            for _ in range(300):
                picked = [list(orders[rng.integers(len(orders))]) for _ in tasks]
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    c = _compare_paired_values(
                        measure, np.concatenate(base),
                        np.concatenate([values[order] for values, order in zip(cand, picked)]),
                        value_type="numeric")
                found.append((c.p_value, c.ci_low, c.ci_high))
            p, low, high = map(np.array, zip(*found))
            print(f"{candidate} against {baseline}, {measure}: over 300 renumberings p_value runs from "
                  f"{p.min():.4f} to {p.max():.4f} (below 0.05 in {100 * (p < 0.05).mean():.0f}%), "
                  f"ci_low from {low.min():.1f} to {low.max():.1f}, ci_high from {high.min():.1f} to {high.max():.1f}")
    logging.getLogger("mlflow").setLevel(logging.INFO)

    if args.pr17:
        say("5. The permutation test of pull request 17 (compare.py) on the same rows")
        sys.path.insert(0, str(args.pr17))
        import compare as pr17
        table = runs.astype({"passed": float, "wrote_tests": float})
        rows = []
        for measure in MEASURES:
            for c in pr17.compare(table, measure, arms=ARMS):
                rows.append({"measure": measure, "pair": f"{c.arm} - {c.versus}", "difference": c.difference,
                             "low": c.low, "high": c.high, "spread": c.spread,
                             "p_value (Holm, 3 pairs)": c.p_value, "verdict": c.verdict})
        print(pd.DataFrame(rows).round(4).to_string(index=False))

    say("6. Traces into an evaluation dataset (the 3.19.0 'regression tests from traces' path)")
    from mlflow.genai import datasets
    experiment_id = mlflow.get_experiment_by_name("trial-with-repeat").experiment_id
    dataset = datasets.create_dataset(name="plain-runs", experiment_id=[experiment_id])
    dataset.merge_records(by_arm["plain"])
    records = dataset.to_df()
    print(f"merged {len(by_arm['plain'])} traces of the plain arm -> {len(records)} records")
    print("columns:", list(records.columns))
    first = records.iloc[0]
    for column in records.columns:
        print(f"  {column}: {str(first[column])[:160]}")

    other = datasets.create_dataset(name="plain-runs-without-repeat", experiment_id=[experiment_id])
    other.merge_records(by_arm_plain_inputs["plain"])
    print(f"\nwithout the repeat number in the inputs: {len(by_arm_plain_inputs['plain'])} traces -> "
          f"{len(other.to_df())} records (records with the same inputs are merged)")

    say("7. Running that dataset as a regression test")
    # A regression test runs the agent again on the recorded inputs. No model can
    # be called from this script, so `predict_fn` hands back what another real run
    # left for the same task and repeat: the guided arm's files.
    guided_files = {(r["task"], r["repeat"]): r["files"] for r in runs[runs.arm == "guided"].to_dict("records")}

    def replay_guided(task: str, repeat: int) -> dict:
        return {"files": guided_files[task, repeat]}

    @mlflow.genai.scorer(name="hidden_tests", pass_if=lambda score: score >= 1)
    def run_hidden_tests(inputs, outputs):
        with tempfile.TemporaryDirectory() as folder:
            for name, text in outputs["files"].items():
                Path(folder, name).write_text(text, encoding="utf-8")
            return hidden_tests(inputs["task"], Path(folder))["score"]

    with mlflow.start_run(run_name="regression: guided files on the plain dataset"):
        result = mlflow.genai.evaluate(data=dataset, predict_fn=replay_guided, scorers=[run_hidden_tests],
                                       quality_criteria="hidden_tests >= 1")
    print("metrics:", {k: round(v, 3) for k, v in result.metrics.items()})
    print("passed:", result.passed, "| reason:", repr(result.reason))

    def broken(task: str, repeat: int) -> dict:
        """The files the task starts with, untouched: what a run that did nothing leaves."""
        start = HERE / "tasks" / task / "start"
        return {"files": files_of(start) if start.is_dir() else {}}

    with mlflow.start_run(run_name="regression: untouched start files"):
        result = mlflow.genai.evaluate(data=dataset, predict_fn=broken, scorers=[run_hidden_tests],
                                       quality_criteria="hidden_tests >= 1")
    print("\nWith the untouched start files in place of an agent's work:")
    print("metrics:", {k: round(v, 3) for k, v in result.metrics.items()})
    print("passed:", result.passed, "| reason:", repr(result.reason)[:400])
    print(f"\nMLflow store of this trial: {store}")


if __name__ == "__main__":
    main()

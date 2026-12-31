"""The dataset made from traces, run as a pytest test with `@mlflow.test`.

    python -m pytest test_regression.py -p mlflow.pytest.plugin -v

`@mlflow.test` is experimental (since MLflow 3.14) and needs its plugin, which
the `-p` option turns on. The plugin starts one MLflow run for the session,
and `evaluate()` inside a test logs to it.
"""

import tempfile
from pathlib import Path

import mlflow
import pytest
from mlflow.genai import datasets

import trial


@pytest.fixture(scope="module")
def recorded(tmp_path_factory):
    """The plain arm's traces as a dataset, and the guided arm's files to replay."""
    mlflow.set_tracking_uri(f"sqlite:///{tmp_path_factory.mktemp('mlflow') / 'mlflow.db'}")
    runs = trial.read_runs()
    traces = trial.log_traces(runs, "regression", repeat_in_inputs=True)
    dataset = datasets.create_dataset(
        name="plain-runs", experiment_id=[mlflow.get_experiment_by_name("regression").experiment_id])
    dataset.merge_records(traces["plain"])
    files = {(r["task"], r["repeat"]): r["files"] for r in runs[runs.arm == "guided"].to_dict("records")}
    return dataset, files


@mlflow.genai.scorer(name="hidden_tests", pass_if=lambda score: score >= 1)
def hidden_tests(inputs, outputs):
    with tempfile.TemporaryDirectory() as folder:
        for name, text in outputs["files"].items():
            Path(folder, name).write_text(text, encoding="utf-8")
        return trial.hidden_tests(inputs["task"], Path(folder))["score"]


@mlflow.test
def test_guided_runs_still_pass(recorded):
    dataset, files = recorded
    result = mlflow.genai.evaluate(
        data=dataset, predict_fn=lambda task, repeat: {"files": files[task, repeat]},
        scorers=[hidden_tests], quality_criteria="hidden_tests >= 1")
    assert result.passed, result.reason


@pytest.mark.xfail(strict=True, reason="a control: the files a task starts with must not pass")
@mlflow.test
def test_untouched_files_fail(recorded):
    dataset, _ = recorded

    def nothing_done(task, repeat):
        start = trial.HERE / "tasks" / task / "start"
        return {"files": trial.files_of(start) if start.is_dir() else {}}

    result = mlflow.genai.evaluate(data=dataset, predict_fn=nothing_done, scorers=[hidden_tests],
                                   quality_criteria="hidden_tests >= 1")
    assert result.passed, result.reason

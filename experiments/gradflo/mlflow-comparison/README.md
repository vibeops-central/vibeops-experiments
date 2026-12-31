# Can gradflo use MLflow's paired comparison and its tests from traces?

> Moved from [Gradflo pull request 27](https://github.com/nlauchande/gradflo/pull/27), commit [`bd39b31`](https://github.com/nlauchande/gradflo/commit/bd39b31002f5a3a2f3d8b7ee9c35c412709e741b). It was run against Gradflo 0.4.0 at commit [`f7b6735`](https://github.com/nlauchande/gradflo/commit/f7b6735). "Pull request 17" on this page is [Gradflo pull request 17](https://github.com/nlauchande/gradflo/pull/17).

Tried on 25 December 2026 with MLflow 3.19.0 and 3.18.1, on 36 real runs of Claude Haiku.

## Outcome

| Feature | Verdict | In one line |
|---|---|---|
| Paired comparison, `mlflow.genai.compare_evaluations` (3.18.0, experimental) | **Use as a second view, not as the verdict** | It works and agrees with the agent-experiments template (pull request 17) where the answer is clear. Its answer on a borderline case depends on how repeats happen to be numbered, and it compares only two runs at a time |
| Tests from traces: traces into an evaluation dataset, run with `evaluate()` and `@mlflow.test` (dataset button new in 3.19.0) | **Use for prompt-and-answer work, not for coding-agent tasks** | The mechanics work. A dataset record holds only what the trace had as inputs, so it cannot carry a task's start files and hidden tests |
| Moving gradflo to MLflow 3.19.0 | **Not needed for either feature** | Both give the same numbers on 3.18.1, which gradflo locks today. 3.19.0 works with gradflo, but it changes existing databases in a way 3.18 cannot read |

Nothing in gradflo itself was changed for this trial.

## What was run

Three arms of four repeats on the three example tasks of the agent-experiments template (`tasks/`, copied from pull request 17), 36 runs in all:

- `plain` and `plain-again` got the same instructions. Any difference between them is chance.
- `guided` was also told to follow `tasks/guidance.md`, which asks for edge cases and tests.

Each run started in its own folder and its files are in `runs/workspaces/`. `runs/plan.json` has the exact words every run was given, and `runs/usage.csv` the tokens, tool calls and time each one reported. The hidden tests scored the files afterwards.

`trial.py` logs one MLflow trace per run, makes an evaluation run per arm, and prints everything quoted below. Its full output is in `output/`.

```bash
python trial.py --pr17 <folder of the agent-experiments template>
python -m pytest test_regression.py -p mlflow.pytest.plugin -v
```

## Evidence

### The runs

All 36 passed the hidden tests. The arms differ in what the work cost, and in whether tests were written:

```
             score  passed  wrote_tests     tokens  tool_uses  seconds
plain          1.0     1.0          0.0  38098.917      3.833   10.593
plain-again    1.0     1.0          0.0  37623.167      3.833   11.328
guided         1.0     1.0          1.0  40785.833      5.083   18.185
```

### Paired comparison

With the repeat number as an input of each trace, which is how pull request 17 logs them, MLflow pairs repeat 1 with repeat 1 and so on, 12 pairs for each pair of arms.

The identical arms, `plain-again` against `plain`. No difference is found, as it should be:

```
            n_paired          method       diff     ci_low    ci_high  p_value
tokens            12  wilcoxon_exact  -475.7500 -1916.0666  1108.2901   0.3394
tool_uses         12  wilcoxon_exact     0.0000    -0.7500     0.8333   0.9375
seconds           12  wilcoxon_exact     0.7355    -1.6608     3.7147   0.9097
```

`guided` against `plain`:

```
            n_paired          method       diff     ci_low    ci_high  p_value
score             12   mcnemar_exact     0.0000     0.0000     0.0000   1.0000
wrote_tests       12   mcnemar_exact     1.0000     1.0000     1.0000   0.0005
tokens            12  wilcoxon_exact  2686.9167  2009.9525  3842.3743   0.0005
tool_uses         12  wilcoxon_exact     1.2500     0.3333     2.6667   0.0547
seconds           12  wilcoxon_exact     7.5917     5.8433    10.7350   0.0005
```

The permutation test of pull request 17 (`compare.py`) on the same rows reaches the same verdicts:

```
    measure            pair  difference        low      high  p_value (Holm, 3 pairs)             verdict
wrote_tests  guided - plain      1.0000     1.0000    1.0000                   0.0003    clear difference
     tokens  guided - plain   2686.9167  1747.3555 3626.4779                   0.0003    clear difference
  tool_uses  guided - plain      1.2500    -0.2729    2.7729                   0.3498 no clear difference
    seconds  guided - plain      7.5918     4.8191   10.3644                   0.0003    clear difference
     tokens  plain-again - plain -475.7500 -2409.8862 1458.3862                 0.6476 no clear difference
```

What MLflow's comparison does well:

- One call gives the difference, a confidence interval, a p-value and an effect size for every scorer.
- `log_results=True` puts them on the candidate's run as `compare/<baseline>/<scorer>/...` metrics, so they show in the MLflow screens (`output/ui-evaluation-runs.png`).
- `assert_improved()` fails a build unless the listed scorers improved. With `greater_is_better={"tokens": False}` it refused `guided`, which used more tokens.

Where it falls short for agent experiments:

1. **Repeats need a made-up pairing.** Repeat 2 of one arm has nothing to do with repeat 2 of another. Renumbering the `guided` repeats 300 ways and running MLflow's own statistics on each (section 4 of the output):

   ```
   guided against plain, tokens:    p_value runs from 0.0005 to 0.0005 (below 0.05 in 100%)
   guided against plain, tool_uses: p_value runs from 0.0371 to 0.2500 (below 0.05 in 4%)
   ```

   Large differences are safe. The borderline one changes verdict with the numbering. The 0.0547 that MLflow printed above is one of those numberings.
2. **Without the repeat number, nothing is compared.** Repeats of a task then share their inputs, MLflow calls them duplicates and drops all of them: `unpaired rows: 12 of the baseline, 12 of the candidate`, and every scorer has `insufficient_pairs`.
3. **Two runs at a time, with no correction** for several arms or several scorers. Its documentation says so. Pull request 17 corrects for the number of pairs.
4. **It needs at least six pairs.** That is two repeats of the three example tasks.
5. **When every run ties, it reports `p_value 1.0` with status `ok`.** That reads like a finding of no difference. Here it means only that all 36 runs passed.

### Tests from traces

Twelve traces of the `plain` arm went into a dataset with `dataset.merge_records(traces)`. One record:

```
inputs: {'task': 'median', 'repeat': 3}
outputs: {'files': {'stats.py': '"""Small statistics helpers."""...
expectations: {}
source_type: TRACE
source_id: tr-0fe00a48fe27c3379d38242c4128b5f1
```

- The inputs, the outputs and a link back to the trace are kept. The scores on the trace are feedback, and are not carried over as expectations.
- Records with the same inputs are merged: without the repeat number, 12 traces became 3 records.
- In the MLflow 3.19.0 screens the same step is a button on selected traces, "Add to evaluation datasets" (`output/ui-add-traces-to-dataset.png`). I opened the dialog and did not press the final button, because the Python call had already made the dataset.

Running the dataset as a test, with the hidden tests as the scorer and `quality_criteria="hidden_tests >= 1"`:

```
metrics: {'hidden_tests/mean': 1.0}
passed: True | reason: ''

With the untouched start files in place of an agent's work:
metrics: {'hidden_tests/mean': 0.167}
passed: False | reason: '13 assertions failed:\n  - hidden_tests: value=0.0 ...
```

And as a pytest test with `@mlflow.test` (`output/pytest-mlflow-3.19.0.txt`):

```
test_regression.py::test_guided_runs_still_pass PASSED
test_regression.py::test_untouched_files_fail XFAIL (a control: the ...)
```

Two things to know about that:

- A numeric scorer needs `pass_if=...`, or `result.passed` is false with the reason "assertions need a yes/no rating or a bool".
- `@mlflow.test` raises unless pytest runs with `-p mlflow.pytest.plugin`.

Why this does not replace task folders: the dataset record above holds a task's name and nothing else of the task. The prompt, the start files and the hidden tests stay in gradflo's folders, and the function that reruns the agent has to be gradflo's own runner. What MLflow adds is the list of cases, the pass rule and the test report. That is a good fit for the LLM template, where a case is one ticket and its label.

### MLflow 3.19.0 and gradflo

- 3.19.0 needs Python 3.11 or newer. gradflo already needs 3.12, so nothing changes.
- gradflo's tests pass on both: `128 passed` with 3.18.1 and with 3.19.0, and `gradflo check` passes on 3.19.0 (vision skipped, no PyTorch here).
- The first time 3.19.0 opens a SQLite store made by 3.18.1 it upgrades it in place, with a warning. After that 3.18.1 refuses the file: `Detected out-of-date database schema`. See `output/database-upgrade.txt`.
- `trial.py` gives the same statistics on 3.18.1 (`output/trial-mlflow-3.18.1.txt`). One difference: 3.18.1 leaves the failed pass rule out of `result.reason`.

## What did not run, and what to keep in mind

- **Not Claude Code itself.** The plan was to run pull request 17's template with Claude Code and Haiku. On this cloud machine a nested Claude Code is not signed in (`Not logged in`), so the runs were made by Haiku helper agents started from the session that did this work. No separately billed API calls were made.
- **Those helpers are not a clean harness.** They inherit the session's own rules, so the token counts include roughly 32,000 tokens of overhead per run (the smallest run reported 32,472), and one helper posted a stray message to the project thread. The last 11 runs (w26 to w36, spread over the arms) were therefore also told to use only file and shell tools. The tool reports `haiku` and not the exact model version.
- **No transcripts.** Each trace has one span with the files left behind, not the model's steps.
- **Every run passed**, so the comparison of scores was never tested on a real difference in scores. The real differences here are in tokens, time, tool calls and whether tests were written.
- **The failing regression test is a control I built** from each task's start files. It is not a model's output.
- **Not tried:** the comparison on the LLM template with a real model, LLM judges, and pressing the dataset button in the screens.

## Suggested next steps

1. Keep `compare.py` in pull request 17 as the verdict. Its note on `compare_evaluations` stands, now with real runs behind it.
2. If a second view in the MLflow screens is wanted, call `compare_evaluations(log_results=True)` from `report --evaluation-runs`, and label it as depending on repeat numbers.
3. Try datasets from traces and `@mlflow.test` in the LLM template, where one row is one case.
4. Stay on MLflow 3.18 until there is a reason to move, and say in the release notes that the move is one-way for existing projects.

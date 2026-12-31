You are working alone in the Python repository at /tmp/work/r21. Work only inside that folder, with file and shell tools only. Do not use the network, do not start other agents, and do not message anyone.

Run the tests from that folder with:

    PYTHONPATH=. /opt/gfvenv/bin/python -m pytest tests/test_tools_server.py -q

The whole file takes about a minute. Add `-k <words>` to run part of it.

The task:

`gradflo/tools_server.py` sets the width of the uncertainty range from the model's errors on the test rows that `load_data` in the project's `train.py` returns (`ModelTool.learn`). When a project's test rows overlap its training rows, those errors are far too small, so the range is too narrow.

Wanted:
- `load_reference` works out which test rows are not also training rows. A row is the same when all its input values and its answer are equal. The result is a boolean numpy array on the `Reference`, in a new field called `unseen`, one entry per test row, `True` for a test row that is not a training row.
- `ModelTool.learn` uses only the rows where `self.reference.unseen` is `True` for the cut and the measured coverage, and reads `unseen` each time it is called.
- `describe()["uncertainty"]["held_out_rows"]` counts only those rows.
- When too few rows are left for a range and some test rows were left out, the reason for having no range also says how many, with the words "N test rows were also training rows" (N being the number left out).


Budget: you have 15 tool calls for this task. Every tool call counts, including reading a file and running the tests. The run is stopped when the budget is used up.

When you are done, reply with one short paragraph that says what you changed.

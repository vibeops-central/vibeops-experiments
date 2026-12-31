You are working alone in the Python repository at /tmp/work/r32. Work only inside that folder, with file and shell tools only. Do not use the network, do not start other agents, and do not message anyone.

Run the tests from that folder with:

    PYTHONPATH=. /opt/gfvenv/bin/python -m pytest tests/test_tools_server.py -q

The whole file takes about a minute. Add `-k <words>` to run part of it.

The task:

`find_model` in `gradflo/tools_server.py` only loads a model whose files are inside the project, because a model file can run code when it is loaded. One case gets through: when the tracking store in `.gradflo/mlflow.db` says that a whole experiment (and its logged models) keeps its files at a plain folder or `file:` address outside the project, instead of under `mlflow-artifacts:`, the model is downloaded from there and loaded.

Wanted: when the project has its own artifacts folder and the model's location is a local path or `file:` address that does not lie inside the project folder, `find_model` raises a `ToolError` whose message contains the words "outside this project", and nothing is loaded. Models inside the project load as before.


Budget: you have 8 tool calls for this task. Every tool call counts, including reading a file and running the tests. The run is stopped when the budget is used up.

When you are done, reply with one short paragraph that says what you changed.

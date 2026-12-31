You are working alone in the Python repository at /tmp/work/r23. Work only inside that folder, with file and shell tools only. Do not use the network, do not start other agents, and do not message anyone.

Run the tests from that folder with:

    PYTHONPATH=. /opt/gfvenv/bin/python -m pytest tests/test_tools_server.py -q

The whole file takes about a minute. Add `-k <words>` to run part of it.

The task:

The tools server in `gradflo/tools_server.py` can send NaN or Infinity, which are not JSON, and a client drops such an answer.

Wanted:
- Every tool result is strict JSON. A number that is NaN or infinite anywhere in a result is sent as the string "NaN", "Infinity" or "-Infinity" instead. For example a logged metric `mape` that is NaN comes back from `describe_model` as `"NaN"` under `test_metrics`.
- A request whose `id` is not text, a number or null, or is NaN or infinite, gets a JSON-RPC error with code -32600 and a null id, and the session goes on.
- When a regression model's own answer for the row is NaN or infinite, `predict` refuses (the tool call is an error and there is no `prediction` in its content), since that is no prediction.


Budget: you have 21 tool calls for this task. Every tool call counts, including reading a file and running the tests. The run is stopped when the budget is used up.

When you are done, reply with one short paragraph that says what you changed.

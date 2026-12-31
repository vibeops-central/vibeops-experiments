The tools server in `gradflo/tools_server.py` can send NaN or Infinity, which are not JSON, and a client drops such an answer.

Wanted:
- Every tool result is strict JSON. A number that is NaN or infinite anywhere in a result is sent as the string "NaN", "Infinity" or "-Infinity" instead. For example a logged metric `mape` that is NaN comes back from `describe_model` as `"NaN"` under `test_metrics`.
- A request whose `id` is not text, a number or null, or is NaN or infinite, gets a JSON-RPC error with code -32600 and a null id, and the session goes on.
- When a regression model's own answer for the row is NaN or infinite, `predict` refuses (the tool call is an error and there is no `prediction` in its content), since that is no prediction.

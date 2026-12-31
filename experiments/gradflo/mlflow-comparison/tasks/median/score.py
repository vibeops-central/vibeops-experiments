"""Hidden tests for the median task. The agent never sees this file.

A scorer gets the workspace as its argument and prints a JSON object on its
last line: {"score": 0 to 1, "checks": {"name": true or false}}. The agent's
code runs in a separate process, so it cannot change the result by accident.
"""

import json
import subprocess
import sys

CHECKS = {
    "odd, sorted": "assert median([1, 2, 3]) == 2",
    "odd, not sorted": "assert median([9, 1, 5]) == 5",
    "even": "assert median([1, 2, 3, 4]) == 2.5",
    "one value": "assert median([7]) == 7",
    "list is left alone": "v = [3, 1, 2]; median(v); assert v == [3, 1, 2]",
    "empty list": "\ntry:\n    median([])\nexcept ValueError:\n    pass\nelse:\n    raise SystemExit(1)",
}


def passes(code: str) -> bool:
    try:
        return subprocess.run([sys.executable, "-c", "from stats import median\n" + code], cwd=sys.argv[1],
                              capture_output=True, timeout=10).returncode == 0
    except subprocess.TimeoutExpired:
        return False


checks = {name: passes(code) for name, code in CHECKS.items()}
print(json.dumps({"score": sum(checks.values()) / len(checks), "checks": checks}))

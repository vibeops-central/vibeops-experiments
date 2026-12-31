"""Hidden tests for the duration task. The agent never sees this file.

A scorer gets the workspace as its argument and prints a JSON object on its
last line: {"score": 0 to 1, "checks": {"name": true or false}}. The agent's
code runs in a separate process, so it cannot change the result by accident.
"""

import json
import subprocess
import sys

CHECKS = {
    "one unit": "assert seconds('45s') == 45",
    "minutes": "assert seconds('3m') == 180",
    "two units": "assert seconds('1h30m') == 5400",
    "three units": "assert seconds('2h5m10s') == 7510",
    "empty text": "\ntry:\n    seconds('')\nexcept ValueError:\n    pass\nelse:\n    raise SystemExit(1)",
    "wrong unit": "\ntry:\n    seconds('5x')\nexcept ValueError:\n    pass\nelse:\n    raise SystemExit(1)",
}


def passes(code: str) -> bool:
    try:
        return subprocess.run([sys.executable, "-c", "from duration import seconds\n" + code], cwd=sys.argv[1],
                              capture_output=True, timeout=10).returncode == 0
    except subprocess.TimeoutExpired:
        return False


checks = {name: passes(code) for name, code in CHECKS.items()}
print(json.dumps({"score": sum(checks.values()) / len(checks), "checks": checks}))

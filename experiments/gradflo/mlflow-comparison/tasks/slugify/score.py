"""Hidden tests for the slugify task. The agent never sees this file.

A scorer gets the workspace as its argument and prints a JSON object on its
last line: {"score": 0 to 1, "checks": {"name": true or false}}. The agent's
code runs in a separate process, so it cannot change the result by accident.
"""

import json
import subprocess
import sys

CHECKS = {
    "two words": "assert slugify('Hello World') == 'hello-world'",
    "extra spaces": "assert slugify('  Hello   World ') == 'hello-world'",
    "punctuation": "assert slugify('Rock & Roll!') == 'rock-roll'",
    "existing hyphens": "assert slugify('a -- b') == 'a-b'",
    "nothing left": "assert slugify('!!!') == ''",
}


def passes(code: str) -> bool:
    try:
        return subprocess.run([sys.executable, "-c", "from slug import slugify\n" + code], cwd=sys.argv[1],
                              capture_output=True, timeout=10).returncode == 0
    except subprocess.TimeoutExpired:
        return False


checks = {name: passes(code) for name, code in CHECKS.items()}
print(json.dumps({"score": sum(checks.values()) / len(checks), "checks": checks}))

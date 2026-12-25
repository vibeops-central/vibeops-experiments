"""usage.py JOB "tokens/tool_uses/ms; ..." — save what the Agent tool reported for each trial, in launch order."""
import json, sys
from pathlib import Path
job, raw = sys.argv[1], sys.argv[2]
slots = sorted(p.name for p in Path("/home/user/handoff", job).iterdir() if (p / "ready.json").exists())
vals = [v.strip().split("/") for v in raw.split(";") if v.strip()]
assert len(vals) == len(slots), (len(vals), len(slots))
out = {s: {"subagent_tokens": int(v[0]), "tool_uses": int(v[1]), "duration_ms": int(v[2])} for s, v in zip(slots, vals)}
Path("usage", job + ".json").write_text(json.dumps(out, indent=1))
print(job, len(out))

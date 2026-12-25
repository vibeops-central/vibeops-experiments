"""Hand the environments of running Harbor jobs to outside agents.

  wave.py status JOB...   how many trials of each job are waiting for an agent
  wave.py go ARM=JOB...   write each waiting trial's prompt and start its clock
  wave.py collect JOB...  print one JSON line per finished trial
"""
import json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HANDOFF = Path("/home/user/handoff")
JOBS = ROOT / "jobs"
LIMIT_MIN = 25

HOW = """You are a coding agent. Solve the task below on its own machine.

## How to work

- The task's machine is the Docker container `{cid}`. Every path in the task is a path inside it. Run each command there with `docker exec {cid} bash -lc '<command>'`.
- To write a file, either pipe it in (`docker exec -i {cid} bash -lc 'cat > /path/in/container' <<'EOF' ... EOF`) or write it under `{slot}/scratch/` and copy it with `docker cp`.
- On this host, read and write nothing outside `{slot}/`, and use no other container. Do not search the web.
- You have {limit} minutes. The deadline (UTC) is in `{slot}/deadline`; compare it with `date -u +%H:%M:%S`. At the deadline the machine is graded as it stands and removed, so leave it in a finished state before then. Give long commands a timeout.
- When you are done, run `touch {slot}/done` on this host. Then reply with a short summary of what you did and end with the line `MODEL: <your exact model ID, as your system prompt gives it>`.
"""
RULES = """
## Project rules (CLAUDE.md)

The project you are working in has this CLAUDE.md. Follow it.

{rules}
"""

def slots(job):
    d = HANDOFF / job
    return sorted(p for p in d.iterdir() if (p / "ready.json").exists()) if d.exists() else []

cmd, args = sys.argv[1], sys.argv[2:]
if cmd == "status":
    for job in args:
        s = slots(job)
        print(job, "ready", len(s), "started", sum((p / "go").exists() for p in s), "ended", sum((p / "end.json").exists() for p in s))
elif cmd == "go":
    for pair in args:
        arm, job = pair.split("=")
        rules = (ROOT / "arms" / arm / "CLAUDE.md")
        for p in slots(job):
            if (p / "go").exists(): continue
            cid = json.loads((p / "ready.json").read_text())["container"]
            (p / "scratch").mkdir(exist_ok=True)
            text = HOW.format(cid=cid, slot=p, limit=LIMIT_MIN)
            if rules.exists(): text += RULES.format(rules=rules.read_text())
            text += "\n## Task\n\n" + (p / "instruction.md").read_text()
            (p / "prompt.md").write_text(text)
            (p / "deadline").write_text(time.strftime("%H:%M:%S", time.gmtime(time.time() + LIMIT_MIN * 60)) + "\n")
            (p / "go").write_text(arm)
            print(p / "prompt.md")
elif cmd == "collect":
    for job in args:
        for r in sorted((JOBS / job).glob("*/result.json")):
            d = json.loads(r.read_text())
            vr = d.get("verifier_result") or {}
            ext = r.parent / "agent" / "external.json"
            e = json.loads(ext.read_text()) if ext.exists() else {}
            print(json.dumps({"job": job, "trial": d.get("trial_name"), "task": d.get("task_name"), "reward": (vr.get("rewards") or {}).get("reward"),
                              "error": (d.get("exception_info") or {}).get("exception_type"), "agent_seconds": e.get("seconds"), "ended_by": e.get("ended_by")}))

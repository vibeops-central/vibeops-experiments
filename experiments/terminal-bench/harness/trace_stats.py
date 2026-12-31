"""trace_stats.py EVENTS.jsonl[.gz] TRIALS.csv OUT.csv -- what each trial's `docker exec` trace shows about the VibeOps rules.

The trace is `docker events` output: every command an agent ran on its task machine. It shows whether a command
mentioned the rule files, not whether the files were good, so treat it as a rough signal.
"""
import csv, gzip, json, sys
from collections import defaultdict

ev, trials, out = sys.argv[1:4]
op = gzip.open if ev.endswith(".gz") else open
seen = defaultdict(lambda: {"exec_commands": 0, "first_acceptance": None, "first_checks": None, "last_run": 0})
with op(ev, "rt", errors="replace") as f:
    for line in f:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        act = e.get("action") or e.get("Action", "")
        if not act.startswith("exec_create"):
            continue
        proj = e.get("trial_project") or e.get("Actor", {}).get("Attributes", {}).get("com.docker.compose.project", "")
        s = seen[proj]
        s["exec_commands"] += 1
        n = s["exec_commands"]
        if "ACCEPTANCE" in act and s["first_acceptance"] is None:
            s["first_acceptance"] = n
        if "vibeops" in act and "checks" in act and s["first_checks"] is None:
            s["first_checks"] = n
        if "last-run" in act:
            s["last_run"] += 1
rows = []
for r in csv.DictReader(open(trials)):
    s = seen.get(r["trial"].lower() + "__env")
    if s is None:
        continue
    rows.append({"arm": r["arm"], "job": r["job"], "trial": r["trial"], "task": r["task"], "valid": r["valid"], "reward": r["reward"],
                 "exec_commands": s["exec_commands"], "mentions_acceptance": int(s["first_acceptance"] is not None),
                 "acceptance_at_command": s["first_acceptance"] or "", "mentions_checks": int(s["first_checks"] is not None),
                 "mentions_last_run": int(s["last_run"] > 0)})
with open(out, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
by = defaultdict(list)
for r in rows:
    if r["valid"] == "1":
        by[r["arm"]].append(r)
for a, rs in sorted(by.items()):
    n = len(rs)
    print(f"{a}: {n} traced trials; acceptance file {sum(r['mentions_acceptance'] for r in rs)}, checks {sum(r['mentions_checks'] for r in rs)}, last-run {sum(r['mentions_last_run'] for r in rs)}; median commands {sorted(r['exec_commands'] for r in rs)[n // 2]}")

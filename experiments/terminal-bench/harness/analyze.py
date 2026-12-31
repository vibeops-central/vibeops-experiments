"""analyze.py JOBS_DIR USAGE_DIR OUT_DIR -- one row per trial, then per-arm and per-task tables.

Official metric: the Terminal-Bench verifier's reward (1 = every check passed).
Secondary metric (ours, not Terminal-Bench's): share of the verifier's individual checks that passed.
"""
import csv, json, sys
from collections import defaultdict
from pathlib import Path

jobs_dir, usage_dir, out = map(Path, sys.argv[1:4])
ARMS = {"haiku-plain-A": ("baseline-A", "haiku", "plain"), "haiku-plain-B": ("baseline-B", "haiku", "plain")}
for w in ("w1", "w2", "w2r", "w3", "w4"):
    for m in ("haiku", "sonnet"):
        for r in ("plain", "vibeops"):
            ARMS[f"{w}-{m}-{r}"] = (f"{m}-{r}", m, r)
not_started = set()
ns = usage_dir / "w1-not-started.json"
if ns.exists():
    d = json.loads(ns.read_text())
    not_started = {x[1] if isinstance(x, list) else x for x in d}


def leaves(node, acc):
    if isinstance(node, dict):
        if "criteria" in node and isinstance(node["criteria"], list):
            for c in node["criteria"]:
                if isinstance(c, dict) and "value" in c:
                    acc.append(float(c["value"] or 0))
        for v in node.values():
            leaves(v, acc)
    elif isinstance(node, list):
        for v in node:
            leaves(v, acc)


rows = []
for job in sorted(ARMS):
    jd = jobs_dir / job
    if not jd.is_dir():
        continue
    usage = {}
    up = usage_dir / f"{job}.json"
    if up.exists():
        usage = json.loads(up.read_text())
    for td in sorted(p for p in jd.iterdir() if (p / "result.json").exists()):
        res = json.loads((td / "result.json").read_text())
        task = res.get("task_name", "").split("/")[-1]
        vr = res.get("verifier_result") or {}
        reward = (vr.get("rewards") or {}).get("reward")
        err = (res.get("exception_info") or {}).get("exception_type")
        acc = []
        rd = td / "verifier" / "reward-details.json"
        if rd.exists():
            leaves(json.loads(rd.read_text()), acc)
        ext = {}
        ep = td / "agent" / "external.json"
        if ep.exists():
            ext = json.loads(ep.read_text())
        u = usage.get(td.name, {})
        valid = td.name not in not_started and f"{job}/{td.name}" not in not_started
        rows.append({
            "arm": ARMS[job][0], "model": ARMS[job][1], "rules": ARMS[job][2], "job": job, "trial": td.name, "task": task,
            "valid": int(valid), "reward": "" if reward is None else reward, "error": err or "",
            "checks_passed": sum(1 for a in acc if a >= 1) if acc else "", "checks_total": len(acc) if acc else "",
            "agent_seconds": round(ext.get("seconds", 0)), "ended_by": ext.get("ended_by", ""),
            "context_tokens_at_end": u.get("subagent_tokens", ""), "tool_uses": u.get("tool_uses", ""),
        })
out.mkdir(parents=True, exist_ok=True)
with open(out / "trials.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)

arms = sorted({r["arm"] for r in rows})
tasks = sorted({r["task"] for r in rows})
ok = [r for r in rows if r["valid"]]
lines = []


def cell(rs):
    g = [r for r in rs if r["reward"] != ""]
    if not rs:
        return "–"
    s = f"{sum(1 for r in g if r['reward'] >= 1)}/{len(g)}"
    if len(g) < len(rs):
        s += f" (+{len(rs) - len(g)} ungraded)"
    return s


def share(rs):
    g = [r for r in rs if r["checks_total"] != ""]
    if not g:
        return "–"
    return f"{100 * sum(r['checks_passed'] / r['checks_total'] for r in g) / len(g):.0f}%"


lines += ["## Per arm", "", "| arm | trials run | graded | passed | pass rate | mean share of checks passed | median agent minutes | median tool calls |", "|---|---|---|---|---|---|---|---|"]
summary = {}
for a in arms:
    rs = [r for r in ok if r["arm"] == a]
    g = [r for r in rs if r["reward"] != ""]
    p = sum(1 for r in g if r["reward"] >= 1)
    secs = sorted(r["agent_seconds"] for r in rs)
    tu = sorted(r["tool_uses"] for r in rs if r["tool_uses"] != "")
    summary[a] = {"run": len(rs), "graded": len(g), "passed": p, "pass_rate": p / len(g) if g else None,
                  "check_share": (sum(r['checks_passed'] / r['checks_total'] for r in g if r["checks_total"] != "") / max(1, len([r for r in g if r["checks_total"] != ""])))}
    lines.append(f"| {a} | {len(rs)} | {len(g)} | {p} | {100 * p / len(g):.0f}% | {share(rs)} | {secs[len(secs) // 2] / 60:.1f} | {tu[len(tu) // 2] if tu else '–'} |")
lines += ["", "## Passes per task (passed/graded)", "", "| task | " + " | ".join(arms) + " |", "|---|" + "---|" * len(arms)]
for t in tasks:
    lines.append(f"| {t} | " + " | ".join(cell([r for r in ok if r["arm"] == a and r["task"] == t]) for a in arms) + " |")
lines += ["", "## Mean share of verifier checks passed per task (secondary metric, not Terminal-Bench's)", "", "| task | " + " | ".join(arms) + " |", "|---|" + "---|" * len(arms)]
for t in tasks:
    lines.append(f"| {t} | " + " | ".join(share([r for r in ok if r["arm"] == a and r["task"] == t]) for a in arms) + " |")
inv = [r for r in rows if not r["valid"]]
if inv:
    lines += ["", f"Excluded as invalid (no agent ever started): {len(inv)} trials: " + ", ".join(f"{r['job']}/{r['task']}" for r in inv)]
(out / "summary.md").write_text("\n".join(lines) + "\n")
(out / "summary.json").write_text(json.dumps(summary, indent=1))
print("\n".join(lines))

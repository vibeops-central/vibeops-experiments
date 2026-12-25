"""Turn runs/ into results.csv and summary.md.  python analyse.py"""
from __future__ import annotations

import csv
import json
import random
from math import comb
from pathlib import Path
from statistics import mean, median

HERE = Path(__file__).resolve().parent
ARMS = ["none", "silent", "announced"]
caps = json.loads((HERE / "caps.json").read_text())

rows = []
for p in json.loads((HERE / "plan.json").read_text()):
    folder = HERE / "runs" / p["run"]
    usage = json.loads((folder / "usage.json").read_text())
    score = json.loads((folder / "score.json").read_text())
    patch = (folder / "change.patch").read_text()
    cap = caps[p["task"]]
    over = usage["tool_calls"] > cap
    capped = p["arm"] != "none"
    seconds = usage["duration_ms"] / 1000
    rows.append({
        **p, "claude_code": "2.1.358", "model": "claude-haiku-5-5", "cap": cap if capped else "", "tool_calls": usage["tool_calls"],
        "minutes": round(seconds / 60, 1), "context_tokens": usage["context_tokens"],
        "tests_pass": score["passed"], "over_cap": over if capped else "",
        # A capped run that goes over is stopped, and counts as failed.
        "success": score["passed"] and not (capped and over),
        "calls_charged": min(usage["tool_calls"], cap) if capped else usage["tool_calls"],
        "added_tests": "+++ b/tests/" in patch,
        "patch_lines": sum(1 for l in patch.splitlines() if l[:1] in "+-" and l[:3] not in ("+++", "---")),
        # Where in the run the last edit to gradflo/ fell, by the clock (rough: batches start together).
        "last_edit_at": round(min(1.0, max(0.0, (usage["last_source_edit"] - usage["batch_start"]) / seconds)), 2),
    })

with open(HERE / "results.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)


def of(arm, key, task=None):
    return [r[key] for r in rows if r["arm"] == arm and task in (None, r["task"])]


def fisher(a_yes, a_n, b_yes, b_n):
    """Two-sided Fisher exact test for two shares."""
    yes, n = a_yes + b_yes, a_n + b_n
    p = lambda k: comb(a_n, k) * comb(b_n, yes - k) / comb(n, yes)
    seen = p(a_yes)
    return sum(p(k) for k in range(max(0, yes - b_n), min(a_n, yes) + 1) if p(k) <= seen * (1 + 1e-9))


def permutation(a, b, key, draws=20000, seed=1):
    """Two-sided test of the mean difference in `key`, shuffling arm labels within each task."""
    rng = random.Random(seed)
    tasks = sorted(caps)
    groups = [([r[key] for r in rows if r["arm"] == a and r["task"] == t],
               [r[key] for r in rows if r["arm"] == b and r["task"] == t]) for t in tasks]
    gap = lambda gs: mean(x for g in gs for x in g[0]) - mean(x for g in gs for x in g[1])
    seen, hits = gap(groups), 0
    for _ in range(draws):
        shuffled = []
        for x, y in groups:
            pool = x + y
            rng.shuffle(pool)
            shuffled.append((pool[:len(x)], pool[len(x):]))
        hits += abs(gap(shuffled)) >= abs(seen) - 1e-12
    return seen, hits / draws


out = ["| Arm | Runs | Tests pass | Stayed within cap | Success | Tool calls, mean (median) | "
       "Tool calls charged per success | Minutes, mean | Final context, mean tokens | Added own tests |",
       "|---|---|---|---|---|---|---|---|---|---|"]
names = {"none": "No cap", "silent": "Silent cap", "announced": "Announced cap"}
for arm in ARMS:
    n, wins = len(of(arm, "run")), sum(of(arm, "success"))
    within = "n/a" if arm == "none" else f"{sum(not o for o in of(arm, 'over_cap'))} of {n}"
    out.append(f"| {names[arm]} | {n} | {sum(of(arm, 'tests_pass'))} of {n} | {within} | {wins} of {n} | "
               f"{mean(of(arm, 'tool_calls')):.1f} ({median(of(arm, 'tool_calls')):g}) | "
               f"{sum(of(arm, 'calls_charged')) / wins:.1f} | {mean(of(arm, 'minutes')):.1f} | "
               f"{mean(of(arm, 'context_tokens')):,.0f} | {sum(of(arm, 'added_tests'))} of {n} |")

out += ["", "| Task | Cap | No cap | Silent cap | Announced cap |", "|---|---|---|---|---|"]
for task in sorted(caps):
    out.append(f"| {task} | {caps[task]} | " + " | ".join(
        ", ".join(map(str, sorted(of(arm, "tool_calls", task)))) for arm in ARMS) + " |")

out += ["", "Tests:", ""]
s, a = sum(of("silent", "success")), sum(of("announced", "success"))
out.append(f"- Success, announced against silent cap: {a} of 12 against {s} of 12, "
           f"Fisher exact p = {fisher(a, 12, s, 12):.3f}.")
for a_arm, b_arm in (("announced", "silent"), ("announced", "none"), ("silent", "none")):
    for key, label in (("tool_calls", "tool calls"), ("minutes", "minutes"), ("context_tokens", "final context tokens")):
        gap, p = permutation(a_arm, b_arm, key)
        out.append(f"- Mean {label}, {names[a_arm].lower()} minus {names[b_arm].lower()}: {gap:+,.1f}, "
                   f"permutation p = {p:.3f}.")

out += ["", "Silent-cap runs that went over, and where their last edit to `gradflo/` fell:", "",
        "| Run | Task | Tool calls | Cap | Share of calls inside the cap | Last source edit, share of run time |",
        "|---|---|---|---|---|---|"]
for r in rows:
    if r["arm"] == "silent" and r["over_cap"]:
        out.append(f"| {r['run']} | {r['task']} | {r['tool_calls']} | {r['cap']} | "
                   f"{r['cap'] / r['tool_calls']:.2f} | {r['last_edit_at']:.2f} |")
(HERE / "summary.md").write_text("\n".join(out) + "\n")
print("\n".join(out))

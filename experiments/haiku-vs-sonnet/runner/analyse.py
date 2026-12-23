"""Summaries, intervals and sample-size planning, following the pre-registration.

    uv run python analyse.py 001-trial [more run folders] [--any-id]

--any-id uses the second scores, from tests that accept any type of id (any_id.py makes them).
"""
import json
import sys

import numpy as np

import config as c

DRAWS = 10_000


def load(names: list[str], any_id: bool = False) -> list[dict]:
    runs = [json.loads(p.read_text()) for n in names for p in sorted((c.RUNS / n).glob("*/run.json"))]
    # A finished run is scored a few minutes later; until then it has neither a score nor an error.
    waiting = [r["run_id"] for r in runs if "hidden_score" not in r and not r.get("scoring_error")]
    if waiting:
        print(f"NOT SCORED YET, LEFT OUT: {waiting}\n")
        runs = [r for r in runs if r["run_id"] not in waiting]
    for r in runs:
        r.setdefault("hidden_score", 0.0)
        r.setdefault("working", False)
    if any_id:
        second = {}
        for n in names:
            second |= json.loads((c.RUNS / n / "any-id.json").read_text())
        for r in runs:
            new = second[r["run_id"]]
            r["hidden_score"], r["working"] = new["hidden_score"], new["working"]
            r["hidden_tests"] = {t: t not in new["failed"] for t in r["hidden_tests"]}
    return runs


def cells(runs, arm, key):
    out = {}
    for r in runs:
        if r["arm"] == arm:
            out.setdefault(r["task"], []).append(float(r[key]))
    return {t: np.array(v) for t, v in out.items()}


def balanced(cell):
    """Mean per task, then across tasks."""
    return float(np.mean([v.mean() for v in cell.values()]))


def resample(cell, rng):
    """DRAWS bootstrap values of the task-balanced mean."""
    return np.mean([rng.choice(v, (DRAWS, len(v))).mean(axis=1) for v in cell.values()], axis=0)


def interval(x):
    return tuple(float(q) for q in np.nanpercentile(x, [2.5, 97.5]))


def cost_per_working(runs):
    n = sum(r["working"] for r in runs)
    total = sum(r["cost_usd"] for r in runs)
    return total / n if n else None


def summary(runs):
    rng = np.random.default_rng(20261222)
    rows = []
    for arm in sorted({r["arm"] for r in runs}):
        mine = [r for r in runs if r["arm"] == arm]
        cell = cells(runs, arm, "hidden_score")
        planted = sum(r.get("bugs_planted", 0) for r in mine)
        rows.append({
            "arm": arm, "name": c.ARMS[arm]["name"], "runs": len(mine),
            "hidden": balanced(cell), "hidden_ci": interval(resample(cell, rng)),
            "working": sum(r["working"] for r in mine),
            "said_done": sum(r["claimed"] == "DONE" for r in mine),
            "false_done": sum(r["false_done"] for r in mine),
            "own_pass": sum(r.get("own_tests", {}).get("all_pass", False) for r in mine),
            "bugs": (sum(r.get("bugs_caught", 0) for r in mine), planted),
            "cost": sum(r["cost_usd"] for r in mine), "per_run": np.mean([r["cost_usd"] for r in mine]),
            "per_working": cost_per_working(mine),
            "minutes": np.mean([r["agent_seconds"] for r in mine]) / 60,
            "bad_exits": [r["exit_state"] for r in mine if r["exit_state"] != "ok"],
        })
    return rows


def difference(runs, a, b, key="hidden_score"):
    """Arm a minus arm b: (estimate, interval, draws)."""
    rng = np.random.default_rng(1)
    ca, cb = cells(runs, a, key), cells(runs, b, key)
    draws = resample(ca, rng) - resample(cb, rng)
    return balanced(ca) - balanced(cb), interval(draws), draws


def false_done(runs):
    for r in runs:
        # The reply to "proceed" often has no status line, so the last one given in any message counts.
        said = [t["said"] for t in r["turns"] if t["said"]]
        r["claimed"] = said[-1] if said else None
        r["false_done"] = float(r["claimed"] == "DONE" and not r["working"])
    return runs


def permutation_p(runs, a, b, key):
    """Two-sided: how often shuffling the arms within each task gives as big a difference."""
    rng = np.random.default_rng(2)
    ca, cb = cells(runs, a, key), cells(runs, b, key)
    tasks = sorted(set(ca) & set(cb))
    seen = abs(np.mean([ca[t].mean() - cb[t].mean() for t in tasks]))
    draws = np.zeros(DRAWS)
    for t in tasks:
        both = np.concatenate([ca[t], cb[t]])
        x = rng.permuted(np.tile(both, (DRAWS, 1)), axis=1)
        n = len(ca[t])
        draws += (x[:, :n].mean(axis=1) - x[:, n:].mean(axis=1)) / len(tasks)
    return float((np.sum(np.abs(draws) >= seen - 1e-12) + 1) / (DRAWS + 1))


def comparisons(runs):
    """The tests planned for the Haiku-only experiment."""

    print("\n| Comparison | Measure | Difference in points (95% interval) | p |\n|---|---|---|---|")
    for a, b in ((3, 1), (3, 4), (4, 1)):
        for key in ("working", "false_done", "hidden_score"):
            d, ci, _ = difference(runs, a, b, key)
            print(f"| arm {a} - arm {b} | {key} | {100 * d:+.1f} ({100 * ci[0]:+.1f} to "
                  f"{100 * ci[1]:+.1f}) | {permutation_p(runs, a, b, key):.3f} |")


def main() -> None:
    names = [a for a in sys.argv[1:] if a != "--any-id"]
    runs = false_done(load(names or ["001-trial"], "--any-id" in sys.argv))
    print("| Run | Hidden tests | Working | Own tests | Said | Bugs caught | Cost | Minutes | Steps | Exit |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for r in runs:
        h, own = r.get("hidden_tests", {}), r.get("own_tests", {})
        print(f"| {r['run_id']} | {sum(h.values())} of {len(h)} | {'yes' if r['working'] else 'no'} | "
              f"{own.get('passed')} pass, {own.get('failed')} fail | {r['said']} | "
              f"{r.get('bugs_caught')} of {r.get('bugs_planted')} | ${r['cost_usd']:.3f} | "
              f"{r['agent_seconds'] / 60:.1f} | {sum(t['agent_steps'] or 0 for t in r['turns'])} | "
              f"{r['exit_state']} |")
    print()
    for s in summary(runs):
        print(json.dumps(s, default=lambda x: float(x)))
    for a, b in ((2, 1), (3, 1), (3, 4), (5, 2)):
        if {a, b} <= {r["arm"] for r in runs}:
            d, ci, _ = difference(runs, a, b)
            print(f"arm {a} - arm {b}: {100 * d:+.1f} points ({100 * ci[0]:+.1f} to {100 * ci[1]:+.1f})")
    if {1, 3, 4} <= {r["arm"] for r in runs}:
        comparisons(runs)
    print("\nHidden tests that failed, by task and arm:")
    for t in sorted({r["task"] for r in runs}):
        for arm in sorted({r["arm"] for r in runs}):
            bad = {}
            for r in runs:
                if r["task"] == t and r["arm"] == arm:
                    for k, v in r.get("hidden_tests", {}).items():
                        if not v:
                            bad[k] = bad.get(k, 0) + 1
            print(f"  {t} arm {arm}: {bad or 'none'}")


if __name__ == "__main__":
    main()

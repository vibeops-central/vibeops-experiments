"""How many runs would the full experiment need? Uses the trial's spread and costs, and no model.

    uv run python plan.py 002-trial-harder
"""
import sys

import numpy as np

from analyse import balanced, cells, load

Z = 1.96 + 0.84  # 5% two-sided, 80% power


def main() -> None:
    runs = load(sys.argv[1:] or ["002-trial-harder"])
    cost = {a: float(np.mean([r["cost_usd"] for r in runs if r["arm"] == a])) for a in (1, 2)}
    haiku, sonnet = (cells(runs, a, "hidden_score") for a in (1, 2))
    # Spread of a Haiku run around its own task's mean (task differences don't count).
    left = [x - v.mean() for v in haiku.values() for x in v]
    sd = float(np.sqrt(np.sum(np.square(left)) / (len(left) - len(haiku))))
    print(f"mean cost: haiku ${cost[1]:.3f}, sonnet ${cost[2]:.3f} a run")
    print(f"hidden score: haiku {balanced(haiku):.3f}, sonnet {balanced(sonnet):.3f}; "
          f"haiku spread within a task {100 * sd:.1f} points")
    h, s = cost[1], cost[2]
    p = float(np.mean([r["working"] for r in runs if r["arm"] == 1]))
    print(f"haiku features that work: {100 * p:.0f}%")
    print("| Runs an arm | Smallest detectable difference in hidden score | in share of working features | "
          + " | ".join(f"Cost of five arms if VibeOps costs {f}x" for f in (1.5, 2, 3)) + " |")
    print("|---|---|---|---|---|---|")
    for n in (3, 6, 8, 12, 24, 63):
        score = 100 * Z * sd * np.sqrt(2 / n)
        # Smallest rise from p that is detectable; none if even 100% would not be.
        rise = next((d for d in np.arange(0.01, 1 - p + 0.001, 0.01)
                     if d >= Z * np.sqrt((p * (1 - p) + (p + d) * (1 - p - d)) / n)), None)
        money = " | ".join(f"${n * (h + s + 2 * f * h + f * s):.0f}" for f in (1.5, 2, 3))
        print(f"| {n} | {score:.1f} points | {f'{100 * rise:.0f} points' if rise else 'none'} | {money} |")


if __name__ == "__main__":
    main()

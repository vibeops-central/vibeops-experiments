"""Hidden score against cost per working feature, one dot per arm.

    uv run python chart.py 003-haiku-vibeops ../haiku-vibeops.png
"""
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from analyse import false_done, load, summary  # noqa: E402

COLOR = {1: "#257de0", 3: "#f47230", 4: "#00b894"}
NAME = {1: "Haiku alone", 3: "Haiku + VibeOps", 4: "Haiku, same money"}
INK, SOFT = "#191919", "#666666"


def main() -> None:
    name, out = sys.argv[1:]
    fair = {s["arm"]: s for s in summary(false_done(load([name], any_id=True)))}
    planned = {s["arm"]: s for s in summary(false_done(load([name])))}
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})
    fig, ax = plt.subplots(figsize=(8, 4.6), dpi=200)
    for arm, s in fair.items():
        x, y = s["per_working"], 100 * s["hidden"]
        p = planned[arm]
        px, py = p["per_working"], 100 * p["hidden"]
        if (px, py) != (x, y):
            ax.plot([px, x], [py, y], color=COLOR[arm], lw=1, ls=":", zorder=1)
            ax.scatter(px, py, s=90, facecolors="white", edgecolors=COLOR[arm], linewidths=2, zorder=2)
            ax.annotate(f"with the hidden tests as planned:\n{p['working']} of {p['runs']} work", (px, py),
                        xytext=(0, -12), textcoords="offset points", ha="center", va="top", color=SOFT, fontsize=9)
        ax.scatter(x, y, s=110, color=COLOR[arm], edgecolors="white", linewidths=2, zorder=3)
        left = arm == 3
        ax.annotate(f"{NAME[arm]}\n{s['working']} of {s['runs']} work, ${x:.2f} each", (x, y),
                    xytext=(-10 if left else 10, 0), textcoords="offset points", color=INK,
                    ha="right" if left else "left", va="center")
    ax.set_xlim(0.1, 1.35)
    ax.set_ylim(97, 100.4)
    ax.set_yticks([97, 98, 99, 100], ["97%", "98%", "99%", "100%"])
    ax.xaxis.set_major_formatter(lambda v, _: f"${v:.2f}")
    ax.set_xlabel("Cost per working feature, list price", color=SOFT)
    ax.set_ylabel("Hidden tests passed (axis starts at 97%)", color=SOFT)
    ax.tick_params(colors=SOFT, length=0, pad=6)
    ax.grid(axis="y", color="#e6e6e6", lw=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#cccccc")
    ax.set_title("VibeOps cost Haiku more and did not raise its score", loc="left", color=INK, weight="bold", pad=14)
    fig.tight_layout()
    fig.savefig(out)


if __name__ == "__main__":
    main()

"""Draw the changes in the Pixel 7 Pro's configured skin-temperature cooling vote."""
import csv
import os
from pathlib import Path
import sys

import matplotlib as mpl
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "book"))
from _python.plots import COLORS, apply_style, save_figure_bundle


def main():
    with (HERE / "policy.csv").open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    changes = [rows[0]]
    for row in rows[1:]:
        if row["tpu_cooling_vote"] != changes[-1]["tpu_cooling_vote"]:
            changes.append(row)

    thresholds = [float(row["rising_skin_deg_c"]) for row in changes[1:]]
    # Give the first and last plateaus room for their labels; only ticks mark policy thresholds.
    padding = min(b - a for a, b in zip(thresholds, thresholds[1:]))
    edges = [thresholds[0] - padding, *thresholds, thresholds[-1] + padding]
    values = [float(row["policy_mhz_equivalent"]) for row in changes]
    apply_style()
    fig, ax = plt.subplots(figsize=(3.65, 1.65))
    ax.step(edges, [*values, values[-1]], where="post", color=COLORS["workload_ink"], lw=1.6)
    ax.scatter(thresholds, values[1:], s=9, color=COLORS["workload_ink"], zorder=3)
    for row, value, left, right in zip(changes, values, edges[:-1], edges[1:], strict=True):
        marker = "" if row["named_residency_bin"] else "*"
        ax.annotate(f"{value:,.0f}{marker}", ((left + right) / 2, value),
                    xytext=(0, 4), textcoords="offset points", ha="center", va="bottom",
                    fontsize=7.2, fontweight="bold", color=COLORS["ink"], zorder=5,
                    bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.15})
    ax.set_xticks(thresholds, labels=[f"{t:g}" for t in thresholds])
    ax.set_xlabel("Rising estimated surface temperature (°C)", fontsize=8)
    ax.set_ylabel("Policy request\n(MHz-equivalent)", fontsize=8)
    ax.margins(x=0.015, y=0.17)
    ax.tick_params(axis="both", labelsize=7, length=2.5)
    ax.grid(axis="y", lw=0.45, color=COLORS["grid"])
    ax.set_axisbelow(True)
    for spine in ("right", "top"):
        ax.spines[spine].set_visible(False)

    output = ROOT / "book/contents/chapters/01-moonshot/images/fig-pixel-thermal-policy"
    os.environ.setdefault("SOURCE_DATE_EPOCH", "0")
    with mpl.rc_context({"svg.hashsalt": output.name}):
        save_figure_bundle(fig, output)
    plt.close(fig)


if __name__ == "__main__":
    main()

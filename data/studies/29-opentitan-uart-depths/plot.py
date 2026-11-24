"""Plot selected OpenTitan FIFO configurations and the original equality constraint."""
import csv
import os
from pathlib import Path
import sys

import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "book"))
from _python.plots import COLORS, apply_style, save_figure_bundle


def plot():
    with (HERE / "derived/depths.csv").open(newline="") as source:
        rows = {row["stage"]: row for row in csv.DictReader(source)}
    points = {stage: (int(row["rx_bytes"]), int(row["tx_bytes"])) for stage, row in rows.items()}
    if points["customer"] != points["production"]:
        raise ValueError("The customer revision and production milestone have different queue depths")

    apply_style()
    fig, ax = plt.subplots(figsize=(4.32, 2.95))
    fig.subplots_adjust(left=.14, bottom=.18, top=.98, right=.98)
    limit = max(max(point) for point in points.values()) * 1.16
    ax.set(xlim=(0, limit), ylim=(0, limit), xlabel="Receive queue capacity (bytes)",
           ylabel="Transmit queue capacity (bytes)")
    ticks = sorted({0, *(value for point in points.values() for value in point)})
    ax.set_xticks(ticks)
    ax.set_yticks(ticks)
    ax.grid(axis="both", linewidth=.45, color=COLORS["grid"])
    ax.plot([0, limit], [0, limit], ls=(0, (4, 3)), color=COLORS["muted"], lw=.95)
    ax.text(.42, .47, "Original shared depth", transform=ax.transAxes,
            ha="center", va="bottom", transform_rotates_text=True, rotation=45,
            rotation_mode="anchor", color=COLORS["muted"], fontsize=6.3)

    stages = ["sample", "split", "production"]
    for old, new in zip(stages, stages[1:]):
        ax.annotate("", xy=points[new], xytext=points[old], zorder=3,
                    arrowprops={"arrowstyle": "-|>", "lw": 1.2, "mutation_scale": 9.5,
                                "color": COLORS["designspace_ink"], "shrinkA": 4, "shrinkB": 5})
    for stage, shape in zip(stages, ("o", "s", "D")):
        ax.plot(*points[stage], marker=shape, ms=5.5, color=COLORS["designspace_ink"], zorder=5)
    for stage, label, offset, align in (
        ("sample", "Engineering sample", (-6, 0), "right"),
        ("split", "Separate depth settings", (0, -11), "center"),
        ("production", "Production", (0, 8), "center"),
    ):
        ax.annotate(label, xy=points[stage], xytext=offset, textcoords="offset points",
                    ha=align, va="center", fontsize=6.8, color=COLORS["ink"],
                    bbox={"facecolor": "white", "edgecolor": "none", "pad": .4})
    image_dir = ROOT / "book/contents/chapters/04-representations/images"
    os.environ.setdefault("SOURCE_DATE_EPOCH", "0")
    with mpl.rc_context({"svg.hashsalt": "opentitan-uart-depths"}):
        save_figure_bundle(fig, image_dir / "fig-opentitan-uart-depths", bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    plot()

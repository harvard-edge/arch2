#!/usr/bin/env python3
"""Draw fig-design-cost-by-node: two published sets of chip design cost estimates.

Input: chapter2-leading-node-design-cost.csv beside this script. The figure shows all fifteen
published points, which are the rows whose evidence_type is source-transcribed or
chart-label-transcribed: eight from the 2018 article and seven from Arm's 2023 prospectus.
The two derived shares and the two rows from the SIA summary are not drawn. The CSV column
"plotted" describes an earlier version of the figure and is not read.

The canvas is the printed text width (126 mm), so font sizes are printed sizes.

Usage: python3 generate_fig_design_cost_by_node.py [OUT_DIR]   (default: the chapter's images folder)
"""
import csv
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
sys.path.insert(0, str(ROOT))
from book._python.plots import COLORS, apply_style, save_figure_bundle  # noqa: E402

TEXT_WIDTH_IN = 126 / 25.4
LABEL, TICK = 7.4, 7.1  # points, at the printed width
# vintage: color role, line style, marker, marker size, face color, legend text
STYLE = {
    "2018": ("constraints", "-", "o", 2.6, None, "Article, 2018"),
    "2023": ("workload", (0, (3.2, 1.8)), "s", 4.6, "none", "Arm prospectus, 2023"),
}
# vintage, node, label offset in points, alignment
VALUE_LABELS = (
    ("2018", 28, 0, 11, "center"), ("2018", 7, -6, 8, "right"), ("2018", 5, -6, 8, "right"),
    ("2023", 7, 7, -9, "left"), ("2023", 5, 7, -8, "left"), ("2023", 2, -8, 2, "right"),
)


def main(out_dir):
    with open(HERE / "chapter2-leading-node-design-cost.csv", encoding="utf-8") as fh:
        table = list(csv.DictReader(l for l in fh if not l.startswith("#")))
    published = [
        r for r in table if r["evidence_type"] in ("source-transcribed", "chart-label-transcribed")
    ]
    series = {
        v: {float(r["node_nm"]): float(r["cost_musd"]) for r in published if r["estimate_vintage"].endswith(v)}
        for v in STYLE
    }
    assert sum(map(len, series.values())) == len(published)
    nodes = sorted({n for s in series.values() for n in s}, reverse=True)
    pos = {n: i for i, n in enumerate(nodes)}

    apply_style()
    fig, ax = plt.subplots(figsize=(TEXT_WIDTH_IN, 2.85))
    fig.subplots_adjust(left=0.1, right=0.985, top=0.98, bottom=0.145)
    for v, (role, ls, marker, size, face, text) in STYLE.items():
        points = sorted(series[v].items(), reverse=True)
        color = COLORS[role]
        ax.plot(
            [pos[n] for n, _ in points], [c for _, c in points], color=color, ls=ls, lw=1.1,
            marker=marker, ms=size, mfc=color if face is None else face, mec=color,
            mew=0 if face is None else 0.9, label=text, zorder=4 if face is None else 3,
        )
    box = dict(boxstyle="round,pad=0.12", facecolor="white", edgecolor="none", alpha=0.95)
    for v, node, dx, dy, ha in VALUE_LABELS:
        cost = series[v][node]
        ax.annotate(
            f"${cost:,.0f}M", (pos[node], cost), xytext=(dx, dy), textcoords="offset points",
            ha=ha, va="center", fontsize=TICK, fontweight="bold",
            color=COLORS[STYLE[v][0] + "_ink"], bbox=box, zorder=5,
        )
    ax.set_xticks(range(len(nodes)))
    ax.set_xticklabels([f"{n:g}" for n in nodes])
    ax.set_xlim(-0.4, len(nodes) - 0.6)
    ax.set_ylim(0, 830)
    ax.set_xlabel("Process node (nm)", fontsize=LABEL)
    ax.set_ylabel("Estimated design cost (US$ million)", fontsize=LABEL)
    ax.tick_params(labelsize=TICK, length=2.5, pad=2)
    ax.grid(axis="y", color=COLORS["row"], lw=0.5, zorder=0)
    ax.legend(loc="upper left", frameon=False, fontsize=TICK, handlelength=3.0)
    save_figure_bundle(fig, Path(out_dir) / "fig-design-cost-by-node", bbox_inches=None)
    shared = sorted(set(series["2018"]) & set(series["2023"]))
    print("marks", {v: len(s) for v, s in series.items()}, "of", len(table), "rows")
    print("gap % at shared nodes", {n: round(100 * (series["2018"][n] / series["2023"][n] - 1), 1) for n in shared})


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else HERE.parents[1] / "images")

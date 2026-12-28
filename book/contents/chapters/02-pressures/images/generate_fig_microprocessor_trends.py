#!/usr/bin/env python3
"""Draw fig-microprocessor-trends: five processor series and one accelerator series.

Inputs, in book/contents/chapters/02-pressures/data/fig-microprocessor-trends/:
  - chapter1-micro-trend.csv: four-year maxima from Rupp's sample, 1971 to 2021, without records
    inferred to be GPUs or Xeon Phi processors. derive_chapter1_micro_trend.py recomputes it.
  - chapter2-ai-accelerator-scaling-frontier.csv: published accelerator specifications. The figure
    shows the running maximum of the transistor count, without wafer-scale parts and without
    rows whose count is undisclosed.

Accelerator power ratings, wafer-scale parts, era boundaries, and the design milestones in
chapter2-ai-design-milestones.csv are not drawn (redrawn 2026-12-28).

The canvas is the printed text width (126 mm), so font sizes are printed sizes.

Usage: python3 generate_fig_microprocessor_trends.py [OUT_DIR]   (default: this folder)
"""
import csv
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT))
from book._python.plots import COLORS, apply_style, save_figure_bundle  # noqa: E402

DATA = ROOT / "book/contents/chapters/02-pressures/data/fig-microprocessor-trends"
TEXT_WIDTH_IN = 126 / 25.4
LABEL, TICK = 7.4, 7.1  # points, at the printed width


def rows(name):
    with open(DATA / name, encoding="utf-8") as fh:
        return list(csv.DictReader(l for l in fh if not l.startswith("#")))


def processor_series():
    series = {}
    for r in rows("chapter1-micro-trend.csv"):
        series.setdefault(r["series"], []).append((float(r["year"]), float(r["value"])))
    return {k: sorted(v) for k, v in series.items()}


def accelerator_frontier():
    """Running maximum of published transistor counts, in thousands."""
    best, points = 0.0, []
    parts = [
        r
        for r in rows("chapter2-ai-accelerator-scaling-frontier.csv")
        if "Wafer-Scale" not in r["Packaging_Type"]
    ]
    for r in sorted(parts, key=lambda r: int(r["Release_Year"])):
        if r["Transistors_Billion"] == "N/A":
            continue
        count = float(r["Transistors_Billion"]) * 1e6  # billions to thousands
        if count > best:
            best = count
            points.append((int(r["Release_Year"]), count))
    return points


# key, color role, marker, marker size, label, height of the label on the vertical axis
SERIES = (
    ("transistors", "designspace", "o", 2.2, "Transistors, processors\n(thousands)", 1.3e7),
    ("specint", "workload", "s", 2.6, "Single-thread speed\n(SPECint score × 1,000)", 2.0e5),
    ("frequency", "methods", "D", 2.5, "Clock frequency (MHz)", 5.5e3),
    ("cpu_watts", "constraints", "v", 2.8, "Power (W)", 7e2),
    ("cpu_threads", "evidence", "P", 2.9, "Hardware threads", 6e1),
)
LABEL_X = 2029.5


def main(out_dir):
    cpu, acc = processor_series(), accelerator_frontier()
    assert set(cpu) == {s[0] for s in SERIES}
    apply_style()
    fig, ax = plt.subplots(figsize=(TEXT_WIDTH_IN, 3.55))
    fig.subplots_adjust(left=0.125, right=0.745, top=0.985, bottom=0.115)
    ax.set_yscale("log")

    def label(text, point, y, color):
        ax.annotate(
            text, point, xytext=(LABEL_X, y), textcoords="data", annotation_clip=False,
            fontsize=TICK, color=color, va="center", ha="left",
            arrowprops=dict(arrowstyle="-", color=color, lw=0.5, shrinkA=1, shrinkB=2.5),
        )

    # The accelerator line and its hollow triangles lie under the processor marks.
    xs, ys = zip(*acc)
    ax.plot(xs, ys, ls=(0, (3, 1.6)), lw=0.8, color=COLORS["ink"], zorder=3)
    ax.plot(xs, ys, ls="", marker="^", ms=2.6, mfc="white", mec=COLORS["ink"], mew=0.6, zorder=4)
    label("Transistors, GPUs and\nother accelerators\n(thousands)", acc[-1], 9e8, COLORS["ink"])
    drawn = len(acc)
    for key, role, marker, size, text, y in SERIES:
        xs, ys = zip(*cpu[key])
        ax.plot(xs, ys, lw=1.0, color=COLORS[role], zorder=3)
        ax.plot(xs, ys, ls="", marker=marker, ms=size, mew=0, color=COLORS[role], zorder=5)
        label(text, cpu[key][-1], y, COLORS[role + "_ink"])
        drawn += len(xs)

    ax.set_xlim(1969, 2028)
    ax.set_ylim(0.45, 4e9)
    ax.set_xticks(range(1970, 2021, 10))
    ax.set_yticks([1, 1e2, 1e4, 1e6, 1e8])
    ax.set_yticklabels(["1", "100", "10,000", "1 million", "100 million"])
    ax.minorticks_off()
    ax.set_xlabel("Release year", fontsize=LABEL)
    ax.tick_params(labelsize=TICK, length=2.5, pad=2)
    ax.grid(axis="y", color=COLORS["row"], lw=0.5, zorder=0)
    save_figure_bundle(fig, Path(out_dir) / "fig-microprocessor-trends", bbox_inches=None)
    print("marks", drawn, {"accelerators": len(acc), **{k: len(v) for k, v in cpu.items()}})


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent)

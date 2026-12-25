#!/usr/bin/env python3
"""Draw fig-ch04-spatial-semantic-dilation from by_file.csv and summary.json.

    python3 plot.py [--output-base PATH]

(a) mean declaration-to-use distance in tokens and (b) mean syntax-tree path, over the
pairs that have one, both against file length, and (c) the mean path to a signal's own uses
against the mean path to uses of other signals in the same module. Every point is a
row of by_file.csv. The fitted slopes and intercepts are read from summary.json.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from book._python.plots import COLORS, apply_style, clean_spines, save_figure_bundle  # noqa: E402

OUT = ROOT / "book/contents/chapters/04-representations/images/fig-tree-path-comparison"
MARKERS = {"common_cells": "o", "axi": "s", "verilog-axis": "^", "verilog-axi": "v",
           "CV32E40P": "D", "ultraembedded": "P", "ZipCPU": "*"}


def scatter(ax, rows: list[dict], x: str, y: str) -> None:
    for name, marker in MARKERS.items():
        pts = [r for r in rows if r["corpus"] == name and r[x] and r[y]]
        special = name == "ZipCPU"
        ax.scatter([float(r[x]) for r in pts], [float(r[y]) for r in pts], marker=marker, s=22 if special else 9,
                   facecolors=COLORS["designspace"] if special else "none",
                   edgecolors=COLORS["ink"] if special else COLORS["methods"],
                   linewidths=0.25 if special else 0.6, alpha=0.85, zorder=3)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-base", type=Path, default=OUT)
    args = parser.parse_args()
    summary = json.loads((HERE / "summary.json").read_text(encoding="utf-8"))
    with (HERE / "by_file.csv").open(encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh) if r["mean_token_distance"]]
    assert {r["corpus"] for r in rows} == set(MARKERS)
    assert len(rows) == summary["files_measured"]

    apply_style()
    fig, grid = plt.subplots(2, 2, figsize=(4.8, 4.5))
    for ax, y, fit, title, ylabel in (
        (grid[0][0], "mean_token_distance", summary["token_distance_fit"], "(a) Token order",
         "Mean declaration-to-use distance (tokens)"),
        (grid[0][1], "mean_tree_distance", summary["tree_path_fit"], "(b) Syntax tree",
         "Mean declaration-to-use path (tree edges)"),
    ):
        pts = [r for r in rows if r[y]]
        assert len(pts) == fit["n"]
        scatter(ax, pts, "tokens", y)
        x = np.array([min(float(r["tokens"]) for r in pts), max(float(r["tokens"]) for r in pts)])
        ax.plot(x, 10 ** fit["intercept"] * x ** fit["slope"], color=COLORS["ink"], lw=0.9, zorder=4)
        ax.text(0.04, 0.96, f"{len(pts)} files\nlog-log slope {fit['slope']:.2f}\n"
                f"95% interval {fit['slope_ci95'][0]:.2f} to {fit['slope_ci95'][1]:.2f}",
                transform=ax.transAxes, va="top", fontsize=5.6, color=COLORS["ink"], zorder=5)
        ax.set(xscale="log", yscale="log", xlim=(20, 1e5), ylim=(0.5, 4e5), xlabel="File length (tokens)", ylabel=ylabel)
        ax.set_title(title, loc="left", pad=4)
    ax = grid[0][1]
    ax.axhline(1, color=COLORS["evidence_ink"], lw=0.9, ls=(0, (4, 2)), zorder=2)
    ax.text(24, 1.25, "declaration-to-reference graph,\none edge by construction", va="bottom", fontsize=5.6,
            color=COLORS["evidence_ink"], zorder=5)

    ax = grid[1][0]
    pairs = [r for r in rows if r["ratio"]]
    assert len(pairs) == summary["files_compared"]
    scatter(ax, pairs, "unrelated_tree", "related_tree")
    values = [float(r[k]) for r in pairs for k in ("related_tree", "unrelated_tree")]
    lim = (np.floor(min(values)) - 1, np.ceil(max(values)) + 1)
    ax.plot(lim, lim, color=COLORS["ink"], lw=0.9, ls=(0, (4, 2)), zorder=2)
    ax.text(0.96, 0.05, f"{len(pairs)} files\ndashed line: equal length", transform=ax.transAxes, ha="right", va="bottom",
            fontsize=5.6, color=COLORS["ink"], zorder=5)
    ax.set(xlim=lim, ylim=lim, xticks=range(5, int(lim[1]) + 1, 5), yticks=range(5, int(lim[1]) + 1, 5),
           xlabel="Mean path to other signals' uses (tree edges)", ylabel="Mean path to the signal's own uses\n(tree edges)")
    ax.set_title("(c) Own uses and other signals' uses", loc="left", pad=4)
    for ax in (*grid[0], grid[1][0]):
        ax.grid(True, which="major", color=COLORS["grid"], linewidth=0.5, zorder=0)
        clean_spines(ax)

    grid[1][1].axis("off")
    grid[1][1].legend(
        handles=[Line2D([], [], linestyle="none", marker=m, markersize=6 if n == "ZipCPU" else 4,
                        markerfacecolor=COLORS["designspace"] if n == "ZipCPU" else "none",
                        markeredgecolor=COLORS["ink"] if n == "ZipCPU" else COLORS["methods"],
                        markeredgewidth=0.3 if n == "ZipCPU" else 0.7, label=n) for n, m in MARKERS.items()],
        loc="center left", frameon=False, handletextpad=0.3, labelspacing=0.7, alignment="left",
        title="Each point is one file", title_fontsize=6)
    fig.tight_layout(w_pad=1.6, h_pad=1.8)
    save_figure_bundle(fig, args.output_base)
    svg = args.output_base.with_suffix(".svg")
    svg.write_text("\n".join(line.rstrip() for line in svg.read_text().splitlines()) + "\n")


if __name__ == "__main__":
    main()

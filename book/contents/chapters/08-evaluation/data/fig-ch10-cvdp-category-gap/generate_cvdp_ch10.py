#!/usr/bin/env python3
"""Plot CVDP pass@1 by task category for chapter 10.

Input: chapter10-cvdp-category-pass1.csv.
Output: book/contents/chapters/08-evaluation/images/fig-ch10-cvdp-category-gap.*

Each row holds eight marks, one per configuration. Configurations with the same printed score
in a category are stacked vertically around the row, and the diamond is one of the eight.

The canvas is 85 percent of the text width, the size at which the book prints it, so font sizes
are printed sizes.

Usage: python3 generate_cvdp_ch10.py [OUT_DIR]   (default: the chapter's images folder)
"""
import csv
import sys
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(ROOT))
from book._python.plots import (
    COLORS,
    apply_style,
    save_figure_bundle,
)  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = (
    Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE.parents[1] / "images"
) / "fig-ch10-cvdp-category-gap"
WIDTH_IN = 0.85 * 126 / 25.4
LABEL, TICK = 7.2, 7.05  # points, at the printed width
STACK = 0.27  # vertical distance between tied marks, in rows
CATEGORIES = [
    ("cid16", "Debugging", COLORS["evidence"]),
    ("cid03", "Specification to RTL", COLORS["designspace"]),
    ("cid04", "RTL modification", COLORS["designspace"]),
    ("cid07", "Lint and QoR improvement", COLORS["designspace"]),
    ("cid02", "RTL completion", COLORS["designspace"]),
    ("cid12", "Testbench stimulus", COLORS["evidence"]),
    ("cid14", "Assertion generation", COLORS["evidence"]),
    ("cid13", "Testbench checker", COLORS["evidence"]),
]


def main():
    with open(HERE / "chapter10-cvdp-category-pass1.csv", encoding="utf-8") as fh:
        rows = list(csv.DictReader(l for l in fh if not l.startswith("#")))
    # The highlighted model is the one with the highest printed overall score.
    overall = [r for r in rows if r["category_id"] == "overall"]
    best_model = max(overall, key=lambda r: float(r["pass_at_1_pct"]))["model"]
    apply_style()
    fig, ax = plt.subplots(figsize=(WIDTH_IN, 3.35))
    fig.subplots_adjust(left=0.315, right=0.985, top=0.99, bottom=0.185)
    drawn, tied = 0, 0
    for y, (cid, label, color) in enumerate(CATEGORIES):
        pts = [r for r in rows if r["category_id"] == cid]
        vals = [float(r["pass_at_1_pct"]) for r in pts]
        ax.plot(
            [min(vals), max(vals)],
            [y, y],
            color=COLORS["grid"],
            lw=2.6,
            zorder=1,
            solid_capstyle="round",
        )
        best = next(float(r["pass_at_1_pct"]) for r in pts if r["model"] == best_model)
        others = Counter(float(r["pass_at_1_pct"]) for r in pts if r["model"] != best_model)
        assert best not in others, "stack the diamond too"
        for value, count in others.items():
            ax.scatter(
                [value] * count,
                [y + STACK * (k - (count - 1) / 2) for k in range(count)],
                s=4.0,
                facecolor="white",
                edgecolor=COLORS["muted"],
                linewidth=0.55,
                zorder=4,
            )
            drawn += count
            tied += count - 1
        ax.scatter([best], [y], s=5.0, marker="D", color=color, linewidth=0, zorder=3)
        drawn += 1
        n = pts[0]["n_problems"]
        ax.text(
            69,
            y,
            f"n = {n}",
            va="center",
            ha="right",
            fontsize=TICK,
            color=COLORS["muted"],
        )
    ax.scatter(
        [],
        [],
        s=4.0,
        facecolor="white",
        edgecolor=COLORS["muted"],
        linewidth=0.55,
        label="Seven other configurations",
    )
    ax.scatter(
        [], [], s=5.0, marker="D", linewidth=0, color=COLORS["muted"], label=best_model + " (best overall)"
    )
    ax.set_yticks(range(len(CATEGORIES)))
    ax.set_yticklabels([c[1] for c in CATEGORIES], fontsize=TICK)
    ax.invert_yaxis()
    ax.set_xlim(0, 69)
    ax.set_ylim(len(CATEGORIES) - 0.4, -0.6)
    ax.set_xlabel("pass@1 (%), five samples per problem", fontsize=LABEL)
    ax.tick_params(
        axis="both", labelsize=TICK, length=2.5, width=0.6, pad=2
    )
    ax.grid(True, axis="x", color=COLORS["row"], linewidth=0.4, zorder=0)
    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.32, -0.155),
        ncol=2,
        frameon=True, facecolor="white", edgecolor="none", framealpha=1.0,
        fontsize=TICK,
        handletextpad=0.2,
        columnspacing=1.2,
        borderaxespad=0.35,
        borderpad=0.15,
    )
    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)
    save_figure_bundle(fig, OUT, bbox_inches=None)
    categories = [r for r in rows if r["category_id"] != "overall"]
    assert drawn == len(categories)
    print("marks", drawn, "of", len(categories), "category rows;", tied, "stacked beside a tie")


if __name__ == "__main__":
    main()

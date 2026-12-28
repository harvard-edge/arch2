#!/usr/bin/env python3
"""Plot ArchEval feedback settings against token cost for chapter 10.

Inputs: chapter10-archeval-settings.csv, chapter10-archeval-l3-per-challenge.csv.
Output: book/contents/chapters/08-evaluation/images/fig-ch10-archeval-feedback-cost.*

In panel (b) the vertical position is the printed value. The horizontal position within a strip
only keeps marks apart, and the geometric mean is a short bar beside the strip, so that no mark
covers another.

The canvas is 90 percent of the text width, the size at which the book prints it, so font sizes
are printed sizes.

Usage: python3 generate_archeval_ch10.py [OUT_DIR]   (default: the chapter's images folder)
"""
import csv
import math
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import to_rgba
from matplotlib.lines import Line2D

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
) / "fig-ch10-archeval-feedback-cost"
WIDTH_IN = 0.9 * 126 / 25.4
LABEL, TICK = 7.2, 7.05  # points, at the printed width
AGENTS = [
    ("GPT-5.5 + Codex", "GPT-5.5", "o", COLORS["workload"]),
    ("MiniSWE + Gemini 3.5 Flash", "Gemini 3.5 Flash", "s", COLORS["designspace"]),
    ("MiniSWE + Gemma 4 31B", "Gemma 4 31B", "^", COLORS["methods"]),
    ("MiniSWE + Gemini 3.1 Flash-Lite", "Flash-Lite", "D", COLORS["constraints"]),
]


# The source calls these settings L1, L2, and L3. The figure spells them out because
# the book uses "Layer 1" to "Layer 3" for something else.
SETTINGS = [("L1", "Full harness"), ("L2", "Container"), ("L3", "Agent only")]


def rows(name):
    with open(HERE / name, encoding="utf-8") as fh:
        return list(csv.DictReader(l for l in fh if not l.startswith("#")))


def spread(heights, gap):
    """Horizontal offsets, in points, that keep marks at the given heights at least gap apart."""
    placed = []
    for h in sorted(heights):
        candidates = sorted(
            (k * gap / 4 * s for k in range(0, 60) for s in (1, -1)), key=lambda x: (abs(x), x)
        )
        x = next(
            c for c in candidates if all(math.hypot(c - px, h - ph) >= gap for px, ph in placed)
        )
        placed.append((x, h))
    return [x for x, _ in placed]


def main():
    settings = rows("chapter10-archeval-settings.csv")
    l3 = rows("chapter10-archeval-l3-per-challenge.csv")
    apply_style()
    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(WIDTH_IN, 3.05), gridspec_kw={"width_ratios": [1, 1.22]}
    )
    fig.subplots_adjust(left=0.118, right=0.995, top=0.93, bottom=0.225, wspace=0.36)

    for agent, short, marker, color in AGENTS:
        pts = {r["setting"]: r for r in settings if r["agent"] == agent}
        xs = [float(pts[s]["mean_mtok"]) for s in ("L1", "L2", "L3")]
        ys = [float(pts[s]["geomean_norm_perf"]) for s in ("L1", "L2", "L3")]
        ax1.plot(xs, ys, color=color, lw=1.0, zorder=2)
        for s, x, y in zip(("L1", "L2", "L3"), xs, ys):
            face = {"L1": color, "L2": to_rgba(color, 0.35), "L3": "white"}[s]
            ax1.scatter([x], [y], marker=marker, s=11 if marker == "D" else 14, zorder=3, color="white")
            ax1.scatter(
                [x],
                [y],
                marker=marker,
                s=11 if marker == "D" else 14,
                zorder=4,
                edgecolor=color,
                linewidth=0.9,
                facecolor=face,
            )
        ax1.plot([], [], color=color, marker=marker, ms=3.2, lw=1.0, label=short)
    ax1.axhline(1.0, color=COLORS["muted"], lw=0.7, ls=(0, (4, 3)), zorder=1)
    ax1.set_xscale("log")
    ax1.set_yscale("log")
    ax1.set_xlim(0.1, 7)
    ax1.set_ylim(0.36, 3.6)
    ax1.set_xticks([0.1, 0.3, 1, 3])
    ax1.set_xticklabels(["0.1", "0.3", "1", "3"])
    ax1.set_yticks([0.5, 1, 2])
    ax1.set_yticklabels(["0.5×", "1×", "2×"])
    ax1.minorticks_off()
    ax1.set_xlabel("Mean tokens per run (millions)", fontsize=LABEL)
    ax1.set_ylabel("Geometric mean vs. baseline", fontsize=LABEL)
    fig.legend(
        *ax1.get_legend_handles_labels(), loc="lower center", bbox_to_anchor=(0.53, -0.012),
        ncol=4, fontsize=TICK, handlelength=1.7, columnspacing=1.3, handletextpad=0.5,
    )
    ink = COLORS["muted"]
    faces = [ink, to_rgba(ink, 0.35), "white"]
    ax1.legend(
        handles=[
            Line2D([], [], ls="", marker="o", ms=4, mec=ink, mew=0.9, mfc=f, label=name)
            for f, (_, name) in zip(faces, SETTINGS)
        ],
        loc="upper left",
        frameon=True,
        facecolor="white",
        edgecolor="none",
        framealpha=1.0,
        borderpad=0.1,
        fontsize=TICK,
        handletextpad=0.3,
    )

    fig.canvas.draw()
    ax2.set_yscale("log")
    ax2.set_ylim(0.01, 20)
    ax2.set_xlim(-0.5, 3.62)
    box = ax2.get_window_extent()
    points_x = box.width * 72 / fig.dpi / 4.12  # points per strip
    points_y = box.height * 72 / fig.dpi / math.log10(20 / 0.01)  # points per decade
    drawn = 0
    n_challenges = len({r["challenge_id"] for r in l3})
    for i, (agent, short, marker, color) in enumerate(AGENTS):
        vals = sorted(
            float(r["norm_perf"])
            for r in l3
            if r["agent"] == agent and r["norm_perf"] != "hf"
        )
        offsets = [i + x / points_x for x in spread([math.log10(v) * points_y for v in vals], 3.65)]
        assert max(offsets) < i + 0.33 and min(offsets) > i - 0.42, (short, offsets)
        drawn += len(vals)
        ax2.scatter(
            offsets,
            vals,
            marker=marker,
            s=4.6 if marker == "D" else 7.5,
            facecolor="white",
            edgecolor=color,
            linewidth=0.65,
            zorder=3,
        )
        gm = math.exp(sum(math.log(v) for v in vals) / len(vals))
        ax2.plot([i + 0.36, i + 0.56], [gm, gm], color=COLORS["ink"], lw=1.6, zorder=4)
        # Printed win rate covers all challenges and counts invalid runs as non-wins.
        pct = next(
            float(r["win_rate_pct"])
            for r in settings
            if r["agent"] == agent and r["setting"] == "L3"
        )
        wins = round(pct * n_challenges / 100)
        assert wins == sum(v >= 1 for v in vals), (agent, wins)
        ax2.text(
            i,
            0.975,
            f"{wins} of {n_challenges}",
            transform=ax2.get_xaxis_transform(),
            ha="center",
            va="top",
            fontsize=TICK,
            color=COLORS["ink"],
        )
    ax2.axhline(1.0, color=COLORS["muted"], lw=0.7, ls=(0, (4, 3)), zorder=1)
    ax2.set_yticks([0.01, 0.1, 1, 10])
    ax2.set_yticklabels(["0.01×", "0.1×", "1×", "10×"])
    ax2.minorticks_off()
    ax2.set_xticks(range(4))
    ax2.set_xticklabels(
        [a[1].replace(" ", "\n", 1) if a[1] != "GPT-5.5" else a[1] for a in AGENTS],
        fontsize=TICK,
    )
    ax2.set_ylabel("Agent-only result vs. baseline", fontsize=LABEL)

    for ax, tag in ((ax1, "(a)"), (ax2, "(b)")):
        ax.text(
            -0.02,
            1.04,
            tag,
            transform=ax.transAxes,
            fontsize=7.4,
            fontweight="bold",
            color=COLORS["ink"],
        )
        ax.tick_params(
            axis="both", labelsize=TICK, length=2.5, width=0.6, pad=2
        )
        ax.grid(True, color=COLORS["row"], linewidth=0.4, zorder=0)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
    save_figure_bundle(fig, OUT, bbox_inches=None)
    print("panel (a) marks", 3 * len(AGENTS), "of", len(settings), "rows; panel (b) marks", drawn, "of", len(l3), "rows")


if __name__ == "__main__":
    main()

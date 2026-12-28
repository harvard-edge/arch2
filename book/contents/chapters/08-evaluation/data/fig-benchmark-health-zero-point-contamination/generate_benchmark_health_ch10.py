"""
Benchmark health figure for Chapter 10 (zero-point flaws and contamination indicators).

Reads two transcribed, per-row-cited CSVs:
- chapter10-agentic-benchmark-flaws.csv  (Zhu et al. 2025, arXiv:2507.02825)
- chapter10-verilog-contamination.csv    (Wang et al. 2025, arXiv:2503.13572, Table I)

Writes SVG, PDF, and 300 DPI PNG to
book/contents/chapters/08-evaluation/images/fig-benchmark-health-zero-point-contamination.*

Two models can have the same two values on the same benchmark. Such a mark is labeled with the
number of models it stands for.

The canvas is the printed text width (126 mm), so font sizes are printed sizes.

Usage: python3 generate_benchmark_health_ch10.py [OUT_DIR]   (default: the chapter's images folder)
"""

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[6]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from book._python.plots import COLORS, apply_style, save_figure_bundle  # noqa: E402

apply_style()

DATA = Path(__file__).resolve().parent
OUT = (
    Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DATA.parents[1] / "images"
) / "fig-benchmark-health-zero-point-contamination"
TEXT_WIDTH_IN = 126 / 25.4
TITLE, LABEL, TICK = 7.6, 7.2, 7.05  # points, at the printed width


def main():
    flaws = pd.read_csv(DATA / "chapter10-agentic-benchmark-flaws.csv", comment="#")
    cont = pd.read_csv(DATA / "chapter10-verilog-contamination.csv", comment="#")

    fig = plt.figure(figsize=(TEXT_WIDTH_IN, 3.0))
    grid = fig.add_gridspec(1, 2, width_ratios=[1.0, 1.35], wspace=0.33, left=0.165, right=0.99, top=0.925, bottom=0.125)
    left = grid[0].subgridspec(2, 1, hspace=1.05)
    ax1, ax1b = fig.add_subplot(left[0]), fig.add_subplot(left[1])
    ax2 = fig.add_subplot(grid[1])

    # (a) Two kinds of flaw on their own axes: a score is out of 100, an error is signed.
    panels = [
        (ax1, "trivial_agent_score", "red", "", (0, 128), [0, 50, 100]),
        (ax1b, "absolute_misestimate", "amber", "////", (-52, 52), [-40, 0, 40]),
    ]
    xlabels = {
        "trivial_agent_score": "Score with no task solved (%)",
        "absolute_misestimate": "Score error (points)",
    }
    for ax, kind, color, hatch, xlim, ticks in panels:
        sub = flaws[flaws["kind"] == kind]
        y = list(range(len(sub)))[::-1]
        for yi, v in zip(y, sub["value_pct"]):
            ax.barh(
                yi,
                v,
                height=0.55,
                color=COLORS[color],
                hatch=hatch,
                edgecolor=COLORS["ink"],
                linewidth=0.5,
                zorder=3,
            )
            ax.text(
                v + 2 if v >= 0 else v - 2,
                yi,
                f"{v:.0f}%" if kind == "trivial_agent_score" else f"{v:+.0f}".replace("-", "\u2212"),
                va="center",
                ha="left" if v >= 0 else "right",
                fontsize=TICK,
                color=COLORS["ink"],
                zorder=5,
            )
        ax.set_yticks(y)
        ax.set_yticklabels([b.replace(" (", "\n(") for b in sub["benchmark"]], fontsize=TICK)
        ax.tick_params(axis="x", labelsize=TICK)
        ax.axvline(0, color=COLORS["ink"], linewidth=0.7, zorder=4)
        ax.set_xlim(*xlim)
        ax.set_xticks(ticks)
        ax.set_ylim(-0.6, len(sub) - 0.4)
        ax.set_xlabel(xlabels[kind], fontsize=LABEL, labelpad=2)
        ax.grid(True, axis="x", color=COLORS["grid"], linewidth=0.5, zorder=0)
    ax1.set_title("Multistep agent benchmarks", fontsize=TITLE, pad=5, x=0.4)
    ax1.text(
        -0.40,
        1.13,
        "(a)",
        transform=ax1.transAxes,
        fontsize=TITLE,
        fontweight="bold",
        ha="right",
    )

    # (b) CDD flag rate against pass@1, two benchmarks distinguished by marker shape.
    styles = {
        "VerilogEval": dict(marker="o", color=COLORS["purple"], s=7.2),
        "RTLLM": dict(marker="s", color=COLORS["blue"], s=6.0),
    }
    for bench, st in styles.items():
        sub = cont[cont["benchmark"] == bench]
        ax2.scatter(
            sub["cdd_pct"],
            sub["pass1_pct"],
            edgecolor=COLORS["ink"],
            linewidth=0.35,
            label=bench,
            zorder=4,
            **st,
        )
    shared = cont.groupby(["benchmark", "cdd_pct", "pass1_pct"]).size()
    for (bench, x, y), count in shared[shared > 1].items():
        ax2.annotate(
            f"{count} models",
            xy=(x, y),
            xytext=(-1, 12.5),
            fontsize=TICK,
            ha="left",
            va="center",
            color=COLORS["ink"],
            arrowprops=dict(
                arrowstyle="-", color=COLORS["muted"], lw=0.5, shrinkA=0, shrinkB=2, relpos=(0.13, 0)
            ),
            zorder=5,
        )
    for model, bench, x, y in [
        ("GPT-4o", "VerilogEval", 88, 62),
        ("GPT-4o", "RTLLM", 88, 48),
        ("GPT-3.5", "VerilogEval", 88, 38),
        ("GPT-3.5", "RTLLM", 104, 20),
        ("DeepSeek-Coder", "RTLLM", 52, 48),
        ("DeepSeek-Coder", "VerilogEval", 52, 28),
    ]:
        r = cont[(cont["model"] == model) & (cont["benchmark"] == bench)].iloc[0]
        ax2.annotate(
            model,
            xy=(r["cdd_pct"], r["pass1_pct"]),
            xytext=(x, y),
            fontsize=TICK,
            ha="right",
            va="center",
            color=COLORS["ink"],
            arrowprops=dict(arrowstyle="-", color=COLORS["muted"], lw=0.5, shrinkB=2),
            zorder=5,
        )
    ax2.set_xlim(-5, 110)
    ax2.set_ylim(-4, 78)
    ax2.set_xlabel("Problems flagged by the similarity test (%)", fontsize=LABEL)
    ax2.set_ylabel("Reported pass@1 (%)", fontsize=LABEL, labelpad=3)
    ax2.set_title("Verilog benchmarks", fontsize=TITLE, pad=5)
    ax2.grid(True, color=COLORS["grid"], linewidth=0.5, zorder=0)
    ax2.tick_params(labelsize=TICK)
    ax2.legend(
        loc="upper left",
        handletextpad=0.3,
        fontsize=TICK,
        frameon=True,
        facecolor="white",
        edgecolor=COLORS["grid"],
    )
    ax2.text(
        -0.135,
        1.028,
        "(b)",
        transform=ax2.transAxes,
        fontsize=TITLE,
        fontweight="bold",
        ha="right",
    )

    save_figure_bundle(fig, OUT, bbox_inches=None)
    plt.close(fig)
    print("bars", len(flaws), "points", len(cont), "distinct positions", len(shared), "shared", shared[shared > 1].to_dict())


if __name__ == "__main__":
    main()

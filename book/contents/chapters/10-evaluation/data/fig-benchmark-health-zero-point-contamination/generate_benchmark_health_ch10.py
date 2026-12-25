"""
Benchmark health figure for Chapter 10 (zero-point flaws and contamination indicators).

Reads two transcribed, per-row-cited CSVs:
- chapter10-agentic-benchmark-flaws.csv  (Zhu et al. 2025, arXiv:2507.02825)
- chapter10-verilog-contamination.csv    (Wang et al. 2025, arXiv:2503.13572, Table I)

Writes SVG, PDF, and 300 DPI PNG to
book/contents/chapters/10-evaluation/images/fig-benchmark-health-zero-point-contamination.*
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
    REPO_ROOT
    / "book"
    / "contents"
    / "chapters"
    / "10-evaluation"
    / "images"
    / "fig-benchmark-health-zero-point-contamination"
)


def main():
    flaws = pd.read_csv(DATA / "chapter10-agentic-benchmark-flaws.csv", comment="#")
    cont = pd.read_csv(DATA / "chapter10-verilog-contamination.csv", comment="#")

    fig = plt.figure(figsize=(7.0, 3.1))
    grid = fig.add_gridspec(1, 2, width_ratios=[1.0, 1.1], wspace=0.26)
    left = grid[0].subgridspec(2, 1, hspace=0.95)
    ax1, ax1b = fig.add_subplot(left[0]), fig.add_subplot(left[1])
    ax2 = fig.add_subplot(grid[1])

    # (a) Two kinds of flaw on their own axes: a score is out of 100, an error is signed.
    panels = [
        (ax1, "trivial_agent_score", "red", "", (0, 116), [0, 25, 50, 75, 100]),
        (ax1b, "absolute_misestimate", "amber", "////", (-46, 46), [-40, -20, 0, 20, 40]),
    ]
    xlabels = {
        "trivial_agent_score": "Score reached with no task solved (%)",
        "absolute_misestimate": "Score error from a flawed check (points)",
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
                fontsize=5.8,
                color=COLORS["ink"],
                zorder=5,
            )
        ax.set_yticks(y)
        ax.set_yticklabels(sub["benchmark"], fontsize=6.0)
        ax.axvline(0, color=COLORS["ink"], linewidth=0.7, zorder=4)
        ax.set_xlim(*xlim)
        ax.set_xticks(ticks)
        ax.set_ylim(-0.6, len(sub) - 0.4)
        ax.set_xlabel(xlabels[kind], fontsize=6.4)
        ax.grid(True, axis="x", color=COLORS["grid"], linewidth=0.5, zorder=0)
    ax1.set_title("Multistep agent benchmarks", fontsize=7.2, pad=5)
    ax1.text(
        -0.36,
        1.12,
        "(a)",
        transform=ax1.transAxes,
        fontsize=7.2,
        fontweight="bold",
        ha="right",
    )

    # (b) CDD flag rate against pass@1, two benchmarks distinguished by marker shape.
    styles = {
        "VerilogEval": dict(marker="o", color=COLORS["purple"], s=22),
        "RTLLM": dict(marker="s", color=COLORS["blue"], s=20),
    }
    for bench, st in styles.items():
        sub = cont[cont["benchmark"] == bench]
        ax2.scatter(
            sub["cdd_pct"],
            sub["pass1_pct"],
            edgecolor=COLORS["ink"],
            linewidth=0.5,
            label=bench,
            zorder=4,
            **st,
        )
    for model, bench, x, y in [
        ("GPT-4o", "VerilogEval", 88, 62),
        ("GPT-4o", "RTLLM", 88, 48),
        ("GPT-3.5", "VerilogEval", 88, 38),
        ("GPT-3.5", "RTLLM", 98, 24),
        ("DeepSeek-Coder", "RTLLM", 53, 48),
        ("DeepSeek-Coder", "VerilogEval", 33, 26),
    ]:
        r = cont[(cont["model"] == model) & (cont["benchmark"] == bench)].iloc[0]
        ax2.annotate(
            model,
            xy=(r["cdd_pct"], r["pass1_pct"]),
            xytext=(x, y),
            fontsize=5.6,
            ha="right",
            va="center",
            color=COLORS["ink"],
            arrowprops=dict(arrowstyle="-", color=COLORS["muted"], lw=0.5, shrinkB=2),
            zorder=5,
        )
    ax2.set_xlim(-5, 110)
    ax2.set_ylim(-4, 78)
    ax2.set_xlabel("Problems flagged by the output-similarity test (%)", fontsize=6.4)
    ax2.set_ylabel("Reported pass@1 (%)", fontsize=6.4)
    ax2.set_title("Verilog benchmarks", fontsize=7.2, pad=5)
    ax2.grid(True, color=COLORS["grid"], linewidth=0.5, zorder=0)
    ax2.legend(
        loc="upper left",
        fontsize=5.8,
        frameon=True,
        facecolor="white",
        edgecolor=COLORS["grid"],
    )
    ax2.text(
        -0.12,
        1.045,
        "(b)",
        transform=ax2.transAxes,
        fontsize=7.2,
        fontweight="bold",
        ha="right",
    )

    save_figure_bundle(fig, OUT)
    plt.close(fig)
    print(f"wrote {OUT.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()

"""Generate fig-ch09-software-porting-wall from the measured CUTLASS, Triton, and vLLM datasets.

Inputs are written by measure_software_porting_wall.py (the retained harness, which is part
of this figure's evidence; bucket definitions live there). Tick labels show each tag and the year of its tagged commit.
Triton is shown as the sum of the selected source trees: directory reorganizations,
vendored headers, and tests prevent an equivalent shared-versus-backend comparison.

Every count covers the tracked files with the extensions listed in the harness (.h, .hpp, .cuh,
.cu, .cpp, .cc, .c, .inl, .py, .td), so the CUTLASS panel is about source files under include/
and not about headers alone. The first asm volatile count is 51 on an axis that ends at 5,000,
and its marker is drawn whole across the axis line.

The canvas is the printed text width (126 mm), so font sizes are printed sizes.

Usage: python3 generate_ch09_software_porting_wall.py [OUT_DIR]   (default: this folder)
"""

import csv
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

repo_root = Path(__file__).resolve().parents[5]
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from book._python.plots import COLORS, apply_style, save_figure_bundle

TEXT_WIDTH_IN = 126 / 25.4
TITLE, LABEL, TICK = 7.6, 7.2, 7.1  # points, at the printed width


def load(name):
    path = repo_root / "book/contents/chapters/02-pressures/data/fig-ch09-money-plot-software-porting-wall" / name
    with open(path, encoding="utf-8") as fh:
        return list(csv.DictReader(l for l in fh if not l.startswith("#")))


def ticks(rows):
    return [
        f"{r['tag'].removesuffix('.0')}\n('{r['tag_commit_date'][2:4]})" for r in rows
    ]


def stacked(ax, rows, series, title, headroom=1.6):
    x = np.arange(len(rows))
    bottom = np.zeros(len(rows))
    for key, label, color, hatch in series:
        vals = np.array([float(r[key]) / 1000.0 for r in rows])
        ax.bar(
            x,
            vals,
            0.6,
            bottom=bottom,
            label=label,
            color=color,
            edgecolor=COLORS["ink"],
            linewidth=0.4,
            hatch=hatch,
            zorder=3,
        )
        bottom += vals
    ax.set_xticks(x)
    ax.set_xticklabels(ticks(rows))
    ax.set_ylabel("Lines (thousands)", fontsize=LABEL)
    ax.set_title(title, loc="left", pad=6, fontsize=TITLE)
    ax.tick_params(labelsize=TICK)
    ax.set_ylim(0, bottom.max() * headroom)
    ax.grid(axis="y", color=COLORS["grid"], linewidth=0.55, zorder=0)
    return x


def generate_figure(out_dir: Path) -> None:
    apply_style()
    cut, tri, vll = (
        load("chapter9-cutlass-porting-wall.csv"),
        load("chapter9-triton-narrow-waist.csv"),
        load("chapter9-vllm-kernel-fragmentation.csv"),
    )
    fig, (a1, a2, a3) = plt.subplots(3, 1, figsize=(TEXT_WIDTH_IN, 4.75))
    fig.subplots_adjust(left=0.105, right=0.885, top=0.96, bottom=0.072, hspace=0.64)

    x = stacked(
        a1,
        cut,
        [
            ("shared_loc", "Other files under include/", COLORS["row"], None),
            ("warp_tb_loc", "Warp/threadblock GEMM", COLORS["workload_tint"], "///"),
            ("arch_loc", "Architecture-specific", COLORS["green"], None),
        ],
        "(a) CUTLASS source files under include/",
    )
    tw = a1.twinx()
    tw.spines["right"].set_visible(True)
    tw.spines["right"].set_color(COLORS["ink"])
    tw.spines["right"].set_linewidth(0.7)
    tw.plot(
        x,
        [int(r["inline_ptx_asm_volatile"]) for r in cut],
        color=COLORS["red"],
        marker="o",
        markersize=3.2,
        linewidth=1.4,
        label="asm volatile (right axis)",
        zorder=5,
        clip_on=False,
    )
    tw.set_ylim(0, 5000)
    tw.set_ylabel(
        "asm volatile occurrences",
        fontsize=LABEL,
        color=COLORS["constraints_ink"],
        labelpad=4,
    )
    tw.tick_params(
        axis="y", labelsize=TICK, labelcolor=COLORS["constraints_ink"]
    )
    h1, l1 = a1.get_legend_handles_labels()
    h2, l2 = tw.get_legend_handles_labels()
    a1.legend(
        h1 + h2,
        l1 + l2,
        loc="upper left",
        fontsize=TICK,
        frameon=True, facecolor="white", edgecolor="none", framealpha=1.0, borderpad=0.15,
        ncol=2,
        columnspacing=0.9,
        handlelength=1.5,
        handletextpad=0.4,
    )

    # Preserve the measured union, without treating directory buckets as comparable
    # estimates of shared compiler code versus target-specific implementation work.
    for row in tri:
        row["selected_tree_loc"] = sum(
            int(row[key])
            for key in (
                "shared_cpp_loc",
                "nvidia_backend_loc",
                "amd_backend_loc",
                "python_loc",
            )
        )
    stacked(
        a2,
        tri,
        [
            (
                "selected_tree_loc",
                "Selected source trees",
                COLORS["designspace_tint"],
                None,
            ),
        ],
        "(b) Triton source-tree footprint",
    )
    a2.legend(loc="upper left", fontsize=TICK, frameon=True, facecolor="white", edgecolor="none", framealpha=1.0, borderpad=0.15)
    a2.text(
        0.03,
        0.78,
        "Includes vendored headers,\nexamples, and tests",
        transform=a2.transAxes,
        fontsize=TICK,
        va="top",
        color=COLORS["muted"],
        bbox=dict(
            boxstyle="round,pad=0.2", facecolor="white", edgecolor="none", alpha=0.92
        ),
        zorder=5,
    )

    stacked(
        a3,
        vll,
        [
            ("attention_loc", "csrc/attention", COLORS["blue"], None),
            ("quant_loc", "csrc/quantization", COLORS["orange"], "///"),
            ("moe_loc", "csrc/moe", COLORS["purple"], "..."),
            ("other_csrc_loc", "Other csrc/", COLORS["row"], None),
        ],
        "(c) vLLM csrc/ source lines",
    )
    a3.legend(
        loc="upper left",
        fontsize=TICK,
        frameon=True, facecolor="white", edgecolor="none", framealpha=1.0, borderpad=0.15,
        ncol=2,
        columnspacing=1.0,
        handlelength=1.5,
        handletextpad=0.4,
    )

    save_figure_bundle(fig, out_dir / "fig-ch09-software-porting-wall", bbox_inches=None)
    plt.close(fig)
    print("releases drawn", len(cut), len(tri), len(vll), "asm markers", len(cut))


if __name__ == "__main__":
    generate_figure(Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent))

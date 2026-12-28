#!/usr/bin/env python3
"""
Chapter 11: open-shuttle submissions per Tiny Tapeout run (2022-2026).

Data: fig-shuttle-cost-democratization-submissions.csv, one row per run,
read from the retained source file of the Tiny Tapeout shuttle catalog, dated 2026-07-27
(tinytapeout-receipts/read_catalog.py writes the table). Counts are catalog entries, not
distinct designs or fabricated or delivered chips. A design ported to a later run
usually counts again (tinytapeout-receipts/design_repeats.py measures this), but
the catalog's asterisked TT03 count leaves out the designs carried over from TT02.
Run this after design_repeats.py, whose summary supplies the asterisk marks. The
cumulative series is computed here from the per-run counts rather than read from
the CSV's CumulativeDesignsCount column; the script asserts that the two agree.

An earlier version of this figure carried a second panel of mask-set and
multi-project-wafer costs by node. Those values were hand-typed and not traceable
to per-row sources, so the panel was removed (2026-09-28 accuracy pass).

The canvas is the printed text width (126 mm), so font sizes are printed sizes.

Usage: python3 plot_shuttle_cost_democratization.py [OUT_DIR]   (default: the chapter's images folder)
"""

import csv
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch

REPO_ROOT = Path(__file__).resolve().parents[5]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from book._python.plots import COLORS, apply_style  # noqa: E402

TEXT_WIDTH_IN = 126 / 25.4
LABEL, TICK = 7.3, 7.05  # points, at the printed width

apply_style()


def _declare_font_stack(svg_path: Path) -> None:
    """Declare the font stack in the SVG for headless text rendering."""
    text = svg_path.read_text(encoding="utf-8")
    font_style = (
        '  <style type="text/css">text, tspan { font-family: Arial, '
        "Helvetica, sans-serif; }</style>\n"
    )
    if "</defs>" in text:
        text = text.replace("</defs>", font_style + "</defs>", 1)
    else:
        text = text.replace("<svg", "<svg><defs>\n" + font_style + "</defs>", 1)
    svg_path.write_text(
        "\n".join(line.rstrip() for line in text.splitlines()) + "\n", encoding="utf-8"
    )


def main() -> None:
    chapter_dir = REPO_ROOT / "book" / "contents" / "chapters" / "11-ecosystem"
    tt_csv = chapter_dir / "data" / "fig-shuttle-cost-democratization-submissions.csv"
    img_dir = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else chapter_dir / "images"
    out_svg = img_dir / "fig-shuttle-cost-democratization.svg"
    out_pdf = img_dir / "fig-shuttle-cost-democratization.pdf"
    out_png = img_dir / "fig-shuttle-cost-democratization.png"

    summary_json = chapter_dir / "data" / "tinytapeout-receipts" / "design-repeats-summary.json"
    summary = json.loads(summary_json.read_text(encoding="utf-8"))
    asterisked = {
        d["run"]
        for d in summary["catalog_check"]["differences"]
        if d["field"] == "SubmittedDesignsCount" and d["source"].endswith("*")
    }

    runs, dates, counts, groups, csv_cumul = [], [], [], [], []
    with open(tt_csv, "r", encoding="utf-8") as f:
        for row in csv.DictReader(line for line in f if not line.startswith("#")):
            runs.append(row["RunName"])
            y, m, _ = row["CloseDate"].split("-")
            dates.append(f"{m}/{y[2:]}")
            counts.append(int(row["SubmittedDesignsCount"]))
            csv_cumul.append(int(row["CumulativeDesignsCount"]))
            pdk = row["PDK"]
            if "SKY130" in pdk:
                groups.append("SKY130")
            elif "SG13G2" in pdk:
                groups.append("SG13G2")
            else:
                groups.append("GF180MCU")

    cumul = np.cumsum(counts)
    assert list(cumul) == csv_cumul, "CSV cumulative column disagrees with per-run sum"

    style = {
        "SKY130": (COLORS["workload"], "", "SkyWater SKY130 (130 nm)"),
        "SG13G2": (COLORS["evidence"], "////", "IHP SG13G2 (130 nm BiCMOS)"),
        "GF180MCU": (COLORS["methods"], "....", "GlobalFoundries GF180MCU (180 nm)"),
    }

    fig, ax = plt.subplots(figsize=(TEXT_WIDTH_IN, 3.6))
    x = np.arange(len(runs))
    for xi, c, g in zip(x, counts, groups):
        color, hatch, _ = style[g]
        ax.bar(
            xi,
            c,
            width=0.68,
            color=color,
            alpha=0.9,
            hatch=hatch,
            edgecolor=COLORS["ink"],
            linewidth=0.35,
            zorder=3,
        )
    ax.set_ylim(0, 800)
    ax.set_ylabel("Designs listed per run", fontsize=LABEL, color=COLORS["ink"])
    ax.grid(True, axis="y", color=COLORS["grid"], linewidth=0.45, zorder=0)
    ax.grid(False, axis="x")
    ax.set_xlim(-0.7, len(runs) - 0.3)
    ax.set_xticks(x)
    ax.set_xticklabels(
        [f"{r}{'*' if r in asterisked else ''} ({d})" for r, d in zip(runs, dates)],
        rotation=90,
        ha="center",
        fontsize=TICK,
        color=COLORS["ink"],
    )
    ax.tick_params(axis="y", labelsize=TICK)

    ax2 = ax.twinx()
    ax2.plot(
        x,
        cumul,
        color=COLORS["constraints"],
        marker="o",
        markersize=2.2,
        linewidth=1.0,
        zorder=5,
    )
    ax2.set_ylim(0, 4800)
    ax2.set_ylabel(
        "Cumulative catalog entries",
        fontsize=LABEL,
        color=COLORS["constraints_ink"],
        labelpad=4,
    )
    ax2.tick_params(axis="y", colors=COLORS["constraints_ink"], labelsize=TICK)
    ax2.spines["right"].set_visible(True)

    ax2.annotate(
        f"{cumul[-1]:,} entries across\n{len(runs)} runs",
        xy=(x[-1], cumul[-1]),
        xytext=(x[-1] - 7.6, 4450),
        arrowprops=dict(arrowstyle="->", color=COLORS["constraints"], linewidth=0.6),
        fontsize=TICK,
        color=COLORS["constraints_ink"],
        ha="left",
        va="center",
        bbox=dict(
            boxstyle="round,pad=0.2",
            facecolor="white",
            edgecolor=COLORS["constraints"],
            linewidth=0.5,
            alpha=0.95,
        ),
        zorder=6,
    )

    handles = [
        Patch(
            facecolor=style[k][0],
            hatch=style[k][1],
            edgecolor=COLORS["ink"],
            linewidth=0.35,
            label=style[k][2],
        )
        for k in ("SKY130", "SG13G2", "GF180MCU")
    ]
    handles.append(
        plt.Line2D(
            [0],
            [0],
            color=COLORS["constraints"],
            marker="o",
            markersize=2.2,
            linewidth=1.0,
            label="Cumulative (right axis)",
        )
    )
    ax.legend(
        handles=handles,
        loc="upper left",
        fontsize=TICK,
        frameon=True,
        framealpha=1.0,
        edgecolor="none",
        borderpad=0.1,
        handletextpad=0.5,
    )

    ax.tick_params(axis="x", length=2, pad=2)
    fig.subplots_adjust(left=0.095, right=0.885, top=0.985, bottom=0.265)
    for out in (out_svg, out_pdf, out_png):
        fig.savefig(out, dpi=300)
    _declare_font_stack(out_svg)
    print(
        f"runs={len(runs)} total={cumul[-1]} max={max(counts)} "
        f"({runs[counts.index(max(counts))]}) first={counts[0]}"
    )


if __name__ == "__main__":
    main()

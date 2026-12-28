#!/usr/bin/env python3
"""Plot nightly Ibex aggregate pass rate above the failing-group raster.

Every date from the first report to the last has its own column, and a date without a report
stays white. The line in panel (a) breaks at every missing date, and a report with no neighbor
on either side is drawn as a dot. The raster is written at 300 dpi in all three files, which
gives each date at least one pixel, and path simplification is off so that no value moves.

The book prints this 6.2-inch canvas 126 mm wide, so PRINT_SCALE converts printed point sizes
to canvas point sizes.

Usage: python3 plot.py [OUT_DIR]   (default: this folder and the chapter's images folder)
"""
import csv
import datetime as dt
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from book._python.plots import (
    COLORS,
    apply_style,
    inject_svg_font_stack,
)  # noqa: E402


CANVAS_IN = 6.2
PRINT_SCALE = CANVAS_IN / (126 / 25.4)
LABEL, TICK = 7.3 * PRINT_SCALE, 7.1 * PRINT_SCALE
DPI = 300


def save(fig, stem):
    for ext in ("svg", "pdf", "png"):
        fig.savefig(stem.with_suffix("." + ext), dpi=DPI)
    inject_svg_font_stack(stem.with_suffix(".svg"))


def d(text):
    return dt.date.fromisoformat(text)


def main(out_dir=None):
    nightly = list(
        csv.DictReader((HERE / "derived/nightly.csv").open(encoding="utf-8"))
    )
    cells = list(
        csv.DictReader((HERE / "derived/group_night.csv").open(encoding="utf-8"))
    )
    first, last = d(nightly[0]["date"]), d(nightly[-1]["date"])
    days = (last - first).days + 1
    fails, seen = {}, {}
    for c in cells:
        name = c["test_name"]
        seen[name] = seen.get(name, 0) + 1
        fails[name] = fails.get(name, 0) + (c["nonpass"] in {"True", "true", "1"})
    order = sorted(seen, key=lambda n: fails[n] / seen[n], reverse=True)
    index = {n: i for i, n in enumerate(order)}
    grid = np.zeros((len(order), days), dtype=int)  # 0 absent, 1 pass, 2 nonpass
    for c in cells:
        grid[index[c["test_name"]], (d(c["date"]) - first).days] = (
            2 if c["nonpass"] in {"True", "true", "1"} else 1
        )

    apply_style()
    matplotlib.rcParams["path.simplify"] = False
    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(CANVAS_IN, 4.05), sharex=True, gridspec_kw={"height_ratios": [1, 2.1]}
    )
    fig.subplots_adjust(left=0.098, right=0.872, top=0.985, bottom=0.135, hspace=0.15)
    xs = [d(r["date"]) for r in nightly]
    ys = [float(r["pass_pct"]) for r in nightly]
    # Break the line at every missing date so that nothing is drawn where there is no report.
    start, drawn = 0, 0
    for i in range(1, len(xs) + 1):
        if i == len(xs) or (xs[i] - xs[i - 1]).days > 1:
            alone = i - start == 1
            ax1.plot(
                xs[start:i],
                ys[start:i],
                color=COLORS["workload"],
                lw=0.7,
                marker="o" if alone else None,
                ms=1.4,
                mew=0,
                zorder=2,
            )
            drawn += i - start
            start = i
    assert drawn == len(nightly) and 85 <= min(ys) and max(ys) <= 100
    ax1.set_ylim(85, 100)
    ax1.set_yticks([85, 90, 95, 100])
    ax1.set_ylabel("Passing runs (%)", fontsize=LABEL, labelpad=2)
    ax1.grid(True, axis="y", color=COLORS["row"], linewidth=0.4, zorder=0)

    cmap = ListedColormap(["#FFFFFF", COLORS["row"], COLORS["constraints"]])
    extent = [mdates.date2num(first) - 0.5, mdates.date2num(last) + 0.5, len(order), 0]
    ax2.imshow(
        grid,
        aspect="auto",
        cmap=cmap,
        vmin=0,
        vmax=2,
        extent=extent,
        interpolation="nearest",
    )
    ax2.xaxis_date()
    ax2.xaxis.set_major_locator(mdates.YearLocator())
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax2.set_yticks([])
    ax2.set_ylabel(
        "Test groups, most often\nfailing at top", fontsize=LABEL
    )
    ax2.legend(
        handles=[
            Patch(color=COLORS["constraints"], label="Nonpassing run recorded"),
            Patch(color=COLORS["row"], label="All runs passed"),
            Patch(
                facecolor="white",
                edgecolor=COLORS["grid"],
                label="No report or group absent",
            ),
        ],
        loc="upper center",
        bbox_to_anchor=(0.5, -0.085),
        ncol=3,
        frameon=False,
        fontsize=TICK,
        handlelength=1.1,
    )
    # The two largest steps and the group that moved most at both (derived/step_attribution.csv).
    steps = list(
        csv.DictReader((HERE / "derived/step_attribution.csv").open(encoding="utf-8"))
    )
    for number, step in enumerate(steps, 1):
        x = mdates.date2num(d(step["shift_report_date"])) - 0.5
        for ax in (ax1, ax2):
            ax.axvline(x, color=COLORS["ink"], lw=0.8, ls=(0, (3, 2)), zorder=4)
        ax1.text(
            x + 8,
            86,
            f"Step {number}, {d(step['shift_report_date']):%B %Y}",
            fontsize=TICK,
            color=COLORS["ink"],
            va="bottom",
        )
    groups = {step["top_group"] for step in steps}
    assert len(groups) == 1
    ax2.annotate(
        "PMP\ngroup",
        xy=(1.0, index[groups.pop()] + 0.5),
        xycoords=("axes fraction", "data"),
        xytext=(5, 0),
        textcoords="offset points",
        fontsize=TICK,
        color=COLORS["ink"],
        va="center",
        annotation_clip=False,
        arrowprops=dict(arrowstyle="-", color=COLORS["ink"], lw=0.6, shrinkA=0, shrinkB=0),
    )
    for ax, tag in ((ax1, "(a)"), (ax2, "(b)")):
        ax.text(
            0.005,
            0.9 if ax is ax1 else 1.02,
            tag,
            transform=ax.transAxes,
            fontsize=LABEL,
            fontweight="bold",
            color=COLORS["ink"],
        )
        ax.tick_params(
            axis="both", labelsize=TICK, length=2.5, width=0.6, pad=2
        )
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
    name = "fig-ch07-ibex-nightly-churn"
    if out_dir is None:
        save(fig, HERE / "figure")
        out_dir = ROOT / "book/contents/chapters/07-feedback/images"
    save(fig, Path(out_dir) / name)
    print("reports", len(nightly), "dates", days, "cells", len(cells), "red", int((grid == 2).sum()))


if __name__ == "__main__":
    main(*sys.argv[1:2])

#!/usr/bin/env python3
"""Plot OpenTitan block labels over time above RTL edit rates by the label in force.

The book prints this 6.2-inch canvas 126 mm wide, so PRINT_SCALE converts printed point sizes
to canvas point sizes.

Usage: python3 plot.py [OUT_DIR]   (default: this folder and the chapter's images folder)
"""
import csv
import datetime as dt
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from book._python.plots import COLORS, apply_style, inject_svg_font_stack  # noqa: E402

CANVAS_IN = 6.2
PRINT_SCALE = CANVAS_IN / (126 / 25.4)
LABEL, TICK, ROW = 7.3 * PRINT_SCALE, 7.1 * PRINT_SCALE, 6.5 * PRINT_SCALE
DPI = 300
STAGE_NAMES = {
    "before D2": "Below feature complete",
    "D2": "Feature complete (D2)",
    "D2S": "Security defenses\nalso complete (D2S)",
    "D3": "Design complete (D3)",
}


def save(fig, stem):
    quiet = {"svg": {"Date": None}, "pdf": {"CreationDate": None}, "png": {}}
    for ext, metadata in quiet.items():
        fig.savefig(stem.with_suffix("." + ext), dpi=DPI, metadata=metadata)
    inject_svg_font_stack(stem.with_suffix(".svg"))


def rows(name):
    return list(csv.DictReader((HERE / "derived" / name).open(encoding="utf-8")))


def num(text):
    return mdates.date2num(dt.datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ"))


def main(out_dir=None):
    apply_style()
    matplotlib.rcParams["svg.hashsalt"] = "opentitan-milestones"
    matplotlib.rcParams["path.simplify"] = False
    spans, returns, rates = rows("timeline.csv"), rows("returns.csv"), rows("edit_rates.csv")
    source = json.loads((HERE / "derived/source.json").read_text(encoding="utf-8"))
    blocks = list(dict.fromkeys(s["block"] for s in spans))
    y = {b: i for i, b in enumerate(blocks)}
    fig = plt.figure(figsize=(CANVAS_IN, 160 / 25.4 * PRINT_SCALE))
    ax = fig.add_axes([0.158, 0.243, 0.834, 0.673])
    bx = fig.add_axes([0.265, 0.052, 0.650, 0.128])

    amber, ink = COLORS["methods"], COLORS["ink"]
    line, done, edge = COLORS["muted"], COLORS["evidence_tint"], COLORS["evidence"]
    merged = []
    for s in spans:
        if merged and [merged[-1][k] for k in ("block", "state", "end")] == [s["block"], s["state"], s["start"]]:
            merged[-1]["end"] = s["end"]
        else:
            merged.append(dict(s))
    drawn = {"open": 0, "waiting": 0, "both": 0, "no record": 0}
    last = max(num(s["end"]) for s in spans)
    for s in merged:
        left, right, i = num(s["start"]), num(s["end"]), y[s["block"]]
        drawn[s["state"]] += 1
        if s["state"] == "open":
            ax.plot([left, right], [i, i], color=line, lw=0.9, solid_capstyle="butt", zorder=2)
        elif s["state"] == "waiting":
            ax.barh(i, right - left, left=left, height=0.72, color=amber, lw=0, zorder=3)
        elif s["state"] == "both":
            ax.barh(i, right - left, left=left, height=0.72, facecolor=done, edgecolor=edge, lw=0.45, zorder=2)
        elif right == last:  # no later status record in the paths followed
            ax.plot(left, i, marker="x", color=ink, ms=3.6, mew=1.0, zorder=5)
    for r in returns:
        x = num(r["date"])
        ax.plot([x, x], [y[r["block"]] - 0.47, y[r["block"]] + 0.47], color=ink, lw=1.3, solid_capstyle="butt", zorder=5)
    ax.set_ylim(len(blocks) - 0.4, -0.6)
    ax.set_xlim(mdates.date2num(dt.date(2019, 10, 1)), last + 4)
    ax.set_yticks(range(len(blocks)), blocks, fontsize=ROW)
    ax.set_xticks([mdates.date2num(dt.date(year, 1, 1)) for year in range(2020, 2027)])
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.grid(True, axis="x", color=COLORS["grid"], linewidth=0.5, zorder=0)
    ax.grid(False, axis="y")
    ax.set_axisbelow(True)
    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)
    ax.tick_params(axis="y", length=0, pad=2)
    ax.tick_params(axis="x", labelsize=TICK, length=2.5, width=0.6, pad=2)
    release = dt.datetime.fromisoformat(source["production_date"]).astimezone(dt.timezone.utc)
    ax.axvline(mdates.date2num(release), color=ink, lw=0.8, ls=(0, (3, 2)), zorder=4)
    fig.legend(
        handles=[
            Line2D([], [], color=line, lw=0.9, label="Below feature complete"),
            Patch(color=amber, label="Feature complete, testing not"),
            Patch(facecolor=done, edgecolor=edge, lw=0.6, label="Both complete"),
            Line2D([], [], color=ink, marker="|", ls="", ms=8, mew=1.3, label="Went back after both"),
            Line2D([], [], color=ink, lw=0.8, ls=(0, (3, 2)), label="Production release"),
            Line2D([], [], color=ink, marker="x", ls="", ms=4, mew=1.0, label="Record ends"),
        ],
        loc="upper center", bbox_to_anchor=(0.53, 0.998), ncol=3, frameon=False, fontsize=TICK,
        handlelength=1.4, columnspacing=1.3, labelspacing=0.35, borderaxespad=0.1,
    )

    for i, r in enumerate(rates):
        value, low, high = (float(r[k]) for k in ("lines_per_90_days", "low95", "high95"))
        bx.barh(i, value, height=0.62, facecolor=COLORS["designspace_tint"], edgecolor=COLORS["designspace"], lw=0.9, zorder=2)
        bx.plot([low, high], [i, i], color=ink, lw=1.0, zorder=3)
        bx.text(high + 12, i, f"{value:.0f}", va="center", fontsize=TICK, color=ink)
    bx.set_yticks(range(len(rates)), [STAGE_NAMES[r["stage"]] for r in rates], fontsize=TICK, linespacing=0.95)
    bx.set_ylim(len(rates) - 0.45, -0.55)
    bx.set_xlim(0, 900)
    bx.set_xticks([0, 200, 400, 600, 800])
    bx.set_xlabel("RTL lines added or deleted, per block per 90 days", fontsize=LABEL, labelpad=2)
    bx.grid(False)
    bx.tick_params(axis="x", labelsize=TICK, length=2.5, width=0.6, pad=2)
    bx.tick_params(axis="y", length=0, pad=3)
    for spine in ("top", "right"):
        bx.spines[spine].set_visible(False)
    fig.text(0.004, 0.921, "(a)", fontsize=LABEL, fontweight="bold", color=ink)
    fig.text(0.004, 0.184, "(b)", fontsize=LABEL, fontweight="bold", color=ink)

    name = "fig-ch03-opentitan-milestones"
    if out_dir is None:
        save(fig, HERE / "figure")
        out_dir = ROOT / "book/contents/chapters/03-lifecycle/images"
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    save(fig, Path(out_dir) / name)
    print("blocks", len(blocks), "returns", len(returns), "segments", drawn)


if __name__ == "__main__":
    main(*sys.argv[1:2])

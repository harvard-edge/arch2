#!/usr/bin/env python3
"""Draw fig-ch02-specialization-energy: where the base processors' energy goes.

Input: chapter2-hameed-component-breakdown.csv beside this script (Hameed et al., ISCA 2010,
Table 3). The figure shows only the transcribed base-processor rows, summed over the H.264
stages, as six shares of the total. The chart-read rows are cross-checks and are not used. The
staged efficiency gains in chapter2-hameed-staged-energy.csv are not drawn (since 2026-12-28).

Usage: python3 generate_hameed_ch02.py [OUT_DIR]   (default: the chapter's images folder)
"""
import csv
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
OUT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE.parents[1] / "images"
sys.path.insert(0, str(ROOT))
from book._python.plots import COLORS, apply_style, save_figure_bundle  # noqa: E402

DATA = HERE / "chapter2-hameed-component-breakdown.csv"
LABELS = [
    ("IF", "Instruction fetch and decode,\nincluding instruction cache"),
    ("Pipeline", "Pipeline registers, buses,\nand clocking"),
    ("D-cache", "Data cache"),
    ("Control", "Control"),
    ("RegFile", "Register file"),
    ("FU", "Functional units\n(the arithmetic)"),
]
totals = {}
with open(DATA, encoding="utf-8") as fh:
    for r in csv.DictReader(l for l in fh if not l.startswith("#")):
        if (r["optimization_stage"] == "base_RISC_CMP" and r["metric"] == "energy_mJ_per_frame"
                and r["evidence_class"] == "transcribed" and r["component"] != "Total" and r["h264_substage"] != "Total"):
            totals[r["component"]] = totals.get(r["component"], 0.0) + float(r["value"])
whole = sum(totals.values())
shares = [100 * totals[k] / whole for k, _ in LABELS]

apply_style()
fig, ax = plt.subplots(figsize=(4.35, 2.5))
y = list(range(len(LABELS)))
ax.barh(y, shares, height=0.62, color=[COLORS["constraints_tint"]] * 5 + [COLORS["evidence"]],
        edgecolor=[COLORS["constraints"]] * 5 + [COLORS["evidence_ink"]], linewidth=0.9, zorder=2)
for yi, s in zip(y, shares):
    ax.text(s + 0.6, yi, f"{s:.1f}%", va="center", fontsize=7.4, fontweight="bold", color=COLORS["ink"])
ax.set_xlim(0, 40)
ax.set_yticks(y)
ax.set_yticklabels([l for _, l in LABELS])
ax.invert_yaxis()
ax.set_xlabel("Share of processor energy (%)", fontsize=8.0)
ax.tick_params(axis="both", labelsize=7.4, length=2.5, width=0.6, pad=2)
ax.grid(True, axis="x", color=COLORS["row"], linewidth=0.4, zorder=0)
for s in ("top", "right", "left"):
    ax.spines[s].set_visible(False)
save_figure_bundle(fig, OUT / "fig-ch02-specialization-energy")
print("total mJ per frame", whole, "shares", [round(s, 1) for s in shares])

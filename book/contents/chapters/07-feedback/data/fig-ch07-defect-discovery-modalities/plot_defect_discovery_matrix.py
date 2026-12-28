#!/usr/bin/env python3
"""Draw fig-ch07-defect-discovery-modalities: CV32E40P RTL issues by finding method.

Input: chapter7-defect-discovery-modalities.csv beside this script, transcribed from the
verification chapter of the OpenHW CV32E40P User Manual. The seven bars are its seven rows,
including the one the source lists as Unknown. The mutant counts of Herdt et al. (ASP-DAC 2021)
in chapter7-herdt-mutation-compliance.csv are not drawn (since 2026-12-28).

Usage: python3 plot_defect_discovery_matrix.py [OUT_DIR]   (default: the chapter's images folder)
"""
import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE.parents[1] / "images"
sys.path.insert(0, str(HERE.parents[5]))
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from book._python.plots import COLORS, apply_style, save_figure_bundle  # noqa: E402

LABEL_PT = 7.3  # the figure is drawn at its printed width
SRC = HERE / "chapter7-defect-discovery-modalities.csv"
LABELS = {
    "Formal verification": "Formal verification",
    "Inspection (human review)": "Inspection by people",
    "Simulation: directed, self-checking test": "Simulation: directed, self-checking",
    "Simulation: step-and-compare with ISS": "Simulation: compared with a model",
    "Simulation: constrained-random": "Simulation: constrained-random",
    "Lint": "Lint",
    "Unknown": "Not recorded",
}
STYLE = {
    "non-simulation": dict(facecolor=COLORS["green"], edgecolor=COLORS["green"]),
    "simulation": dict(facecolor="white", edgecolor=COLORS["blue"], hatch="////"),
    "unknown": dict(facecolor=COLORS["grid"], edgecolor=COLORS["grid"]),
}
with SRC.open(encoding="utf-8") as fh:
    rows = list(csv.DictReader(line for line in fh if not line.startswith("#")))
total = sum(int(r["issues_found"]) for r in rows)

apply_style()
fig, ax = plt.subplots(figsize=(4.96, 2.45))
for y, r in enumerate(rows):
    n = int(r["issues_found"])
    ax.barh(y, n, height=0.6, linewidth=0.8, zorder=3, **STYLE[r["method_group"]])
    ax.text(n + 0.25, y, str(n), va="center", ha="left", fontsize=LABEL_PT, color=COLORS["ink"],
            zorder=4, bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.6})
ax.set_yticks(range(len(rows)), [LABELS[r["modality"]] for r in rows], fontsize=LABEL_PT)
ax.invert_yaxis()
ax.set_xlim(0, 16)
ax.set_xlabel(f"RTL issues found (of {total})", fontsize=LABEL_PT)
ax.tick_params(axis="x", labelsize=LABEL_PT)
ax.tick_params(axis="y", length=0)
ax.grid(True, axis="x", color=COLORS["grid"], linewidth=0.55, zorder=0)
ax.grid(False, axis="y")
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
ax.legend(
    handles=[Patch(linewidth=0.8, label=t, **STYLE[k]) for k, t in (("non-simulation", "Without simulation"), ("simulation", "Simulation"), ("unknown", "Not recorded"))],
    loc="lower right", frameon=True, facecolor="white", edgecolor="none", framealpha=1, fontsize=LABEL_PT,
)
fig.tight_layout()
save_figure_bundle(fig, OUT / "fig-ch07-defect-discovery-modalities")
print("marks", len(rows), "issues", total)

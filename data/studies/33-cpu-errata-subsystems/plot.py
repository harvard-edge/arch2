#!/usr/bin/env python3
"""Draw fig-errata-subsystem-shares from summary.json and class_orders.json.

    python3 plot.py [--output-base PATH]

Each row is one class. The band runs over the class orders, from the smallest to the
largest share the rules give that class. The tick is the share in the recorded order.
The two markers are the shares estimated from each model's labels, with 95% intervals.
The last row has no band. Its tick is the share that matched no rule, which no order changes,
and its markers are the estimated shares that each model placed in no class.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from book._python.plots import COLORS, apply_style, save_figure_bundle  # noqa: E402

OUT = ROOT / "book/contents/chapters/10-evaluation/images/fig-errata-subsystem-shares"
NONE = "None of these"
MODELS = (("labeler_a", "GPT-6.2 Sol labels", "o", COLORS["ink"], -0.17),
          ("labeler_b", "Claude Sonnet 5.6 labels", "s", "white", 0.17))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-base", type=Path, default=OUT)
    args = parser.parse_args()
    summary = json.loads((HERE / "summary.json").read_text(encoding="utf-8"))
    orders = json.loads((HERE / "class_orders.json").read_text(encoding="utf-8"))["orders"]
    classes = summary["classes"]
    order = sorted((c for c in classes if c != NONE), key=lambda c: -classes[c]["rule_share"]) + [NONE]
    rule_share = {c: classes[c]["rule_share"] for c in order}

    apply_style()
    fig, ax = plt.subplots(figsize=(4.8, 4.1))
    for i, c in enumerate(order):
        span = classes[c]["orders"]
        if span:
            ax.barh(i, 100 * (span["max"] - span["min"]), left=100 * span["min"], height=0.66,
                    color=COLORS["evidence_tint"], edgecolor="none", zorder=2)
        ax.plot([100 * rule_share[c]] * 2, [i - 0.33, i + 0.33], color=COLORS["evidence_ink"], lw=1.6,
                solid_capstyle="butt", zorder=3)
        for who, _, marker, face, dy in MODELS:
            share, (low, high) = classes[c][who]["share"], classes[c][who]["ci95"]
            ax.plot([100 * low, 100 * high], [i + dy] * 2, color=COLORS["ink"], lw=0.7, zorder=4)
            ax.plot(100 * share, i + dy, marker=marker, markersize=3.2, markerfacecolor=face,
                    markeredgecolor=COLORS["ink"], markeredgewidth=0.6, zorder=5)
    names = [c.replace("and socket", "or socket") for c in order[:-1]] + ["No class assigned"]
    ax.set_yticks(range(len(order)), names, fontsize=6)
    ax.invert_yaxis()
    ax.set_xlim(0, 36)
    ax.set_xticks(range(0, 36, 5), [f"{t}%" for t in range(0, 36, 5)])
    ax.set_xlabel(f"Share of {summary['errata']:,} published errata")
    ax.grid(axis="x", color=COLORS["grid"], linewidth=0.5, zorder=0)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(axis="y", length=0, pad=3)
    handles = [Line2D([], [], color=COLORS["evidence_ink"], lw=1.6, label="Keyword rules, recorded class order"),
               Patch(facecolor=COLORS["evidence_tint"], label=f"Keyword rules, {orders:,} random class orders"),
               *(Line2D([], [], color=COLORS["ink"], lw=0.7, marker=m, markersize=3.2, markerfacecolor=face,
                        markeredgewidth=0.6, label=label) for _, label, m, face, _ in MODELS)]
    ax.legend(handles=handles, loc="lower right", frameon=False, fontsize=6, bbox_to_anchor=(1.0, 0.02))
    fig.tight_layout()
    save_figure_bundle(fig, args.output_base)
    svg = args.output_base.with_suffix(".svg")
    svg.write_text("\n".join(line.rstrip() for line in svg.read_text().splitlines()) + "\n")


if __name__ == "__main__":
    main()

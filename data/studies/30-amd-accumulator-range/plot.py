"""Draw the Chapter 7 figure offline from the paired AMD observations."""
import argparse
import csv
import sys
from pathlib import Path

import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt

STUDY = Path(__file__).resolve().parent
ROOT = STUDY.parents[2]
sys.path.insert(0, str(ROOT / "book"))
from _python.plots import COLORS, apply_style

FIGURE = "fig-ch07-accumulator-range"
CHAPTER_IMAGES = ROOT / "book/contents/chapters/07-feedback/images"
FORMATS = [("Half", "FP16", "o", "workload"),
           ("Single", "FP32", "s", "designspace"),
           ("Double", "FP64", "^", "methods_ink")]


def plot(observations, destination):
    with observations.open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    devices = sorted({row["device"] for row in rows})
    kintex = next(row for row in rows if (row["device"], row["precision"]) == ("xc7k70t", "Double"))
    apply_style()
    fig, (ratios, example) = plt.subplots(1, 2, figsize=(5.7, 2.34), width_ratios=(1.12, 1.0))
    fig.subplots_adjust(left=.128, right=.994, bottom=.273, top=.86, wspace=.19)
    for precision, label, marker, color in FORMATS:
        selected = {row["device"]: row for row in rows if row["precision"] == precision}
        x = [int(selected[d]["full_luts"]) / int(selected[d]["quarter_luts"]) for d in devices]
        ratios.scatter(x, range(len(devices)), marker=marker, s=16, color=COLORS[color], label=label)
    ratios.set_title("(a)  Cost of the full numerical range", loc="left", pad=8)
    ratios.set_yticks(range(len(devices)), devices)
    ratios.set_ylim(len(devices)-.5, -.65)
    ratios.set_xlim(.85, 6)
    ratios.set_xticks(range(1, 7))
    ratios.set_xlabel("Full-range LUTs / reduced-range LUTs")
    ratios.set_axisbelow(True)
    ratios.grid(axis="x")
    ratios.spines["left"].set_visible(False)
    ratios.tick_params(axis="y", length=0)
    ratios.legend(loc="upper center", bbox_to_anchor=(.5, -.31), ncol=3,
                  borderpad=0, labelspacing=0, handlelength=1.1, columnspacing=1.8)

    example.set_axis_off()
    example.set(xlim=(0, 1), ylim=(0, 1))
    example.set_title("(b)  Kintex-7 with FP64 ports", loc="left", pad=8)
    x = (0.01, .72, .975)
    for position, label in zip(x, ("Configuration", "Full", "Reduced")):
        example.text(position, .90, label, ha="left" if position == x[0] else "right",
                     weight="bold", fontsize=7)
    example.plot([x[0], x[-1]], [.84, .84], color=COLORS["ink"], lw=.7)
    for y, field, label in ((.69,"luts","Lookup tables"), (.53,"dsps","DSP blocks"), (.37,"input_msb","Highest input bit")):
        example.text(x[0], y, label, fontsize=7)
        for side, col in (("full", x[1]), ("quarter", x[2])):
            example.text(col, y, format(int(kintex[f"{side}_{field}"]), "d" if field == "input_msb" else ",d"), ha="right", fontsize=7)
    exponent = int(kintex["quarter_input_msb"]) + 1
    if exponent > int(kintex["full_input_msb"]) or exponent > int(kintex["full_sum_msb"]):
        raise ValueError("Witness exceeds the full-range bounds")
    power = rf"$2^{{{exponent}}}$"
    example.plot([x[0], x[-1]], [.29, .29], color=COLORS["grid"], lw=.75)
    example.text(x[0], .13, f"Output for {power}", fontsize=7)
    example.text(x[1], .13, power, ha="right", fontsize=7)
    example.text(x[2], .13, "NaN", ha="right", weight="bold", fontsize=7)
    example.text(x[0], -.09, "Specified output for a fresh accumulation.", fontsize=6.25, color=COLORS["muted"])
    destination.mkdir(parents=True, exist_ok=True)
    with mpl.rc_context({"svg.hashsalt": FIGURE}):
        for fmt, meta in (("svg",{"Date":None}), ("pdf",{"CreationDate":None}), ("png",{})):
            fig.savefig(destination / f"{FIGURE}.{fmt}", dpi=300, metadata=meta)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--observations", type=Path, default=STUDY / "observations.csv")
    parser.add_argument("--output-dir", type=Path, default=CHAPTER_IMAGES)
    args = parser.parse_args()
    plot(args.observations, args.output_dir)

#!/usr/bin/env python3
"""Extract matched MLPerf run logs and plot interactive throughput as a share of standard.

The share is not a capacity cost of the latency contract: it follows the two target
query rates the submitter set, and the summary records how closely. The summary also
records how close each log's 99th-percentile latencies sit to their bounds.

    python3 reproduce.py                 extract, recompute every output, and draw the figure
    python3 reproduce.py --draw OUT_DIR  draw the figure from the retained paired_throughput.csv only
"""
import collections
import csv
import json
from pathlib import Path
import re
import sys
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE.parent))
from book._python.plots import COLORS, apply_style, save_figure_bundle
from evidence_bundle import verify_sources, record_build
from collect import filter_counts, select_pairs


def number(text, key):
    matches = re.findall(r"^" + re.escape(key) + r"\s*:\s*([\d.]+)", text, re.M)
    assert matches and len(set(matches)) == 1, (key, matches)
    return float(matches[0])


FAMILIES = ("H100-SXM", "H100-NVL", "H200-NVL", "H200-SXM", "B200-SXM")


def shared_operating_point(rows):
    """The largest set of pairs that submitted the same two target query rates."""
    groups = {}
    for r in rows:
        key = (r["family"], r["standard_target_qps"], r["interactive_target_qps"])
        groups.setdefault(key, []).append(r["interactive_fraction"])
    (family, standard, interactive), values = max(
        groups.items(), key=lambda item: len(item[1])
    )
    return {
        "family": family,
        "pairs": len(values),
        "standard_target_qps": standard,
        "interactive_target_qps": interactive,
        "minimum_interactive_fraction": min(values),
        "maximum_interactive_fraction": max(values),
    }


def bound_shares(rows, condition):
    """The larger of a log's two 99th-percentile latencies, as a share of its bound."""
    return [
        max(r[f"{condition}_ttft_p99_share"], r[f"{condition}_tpot_p99_share"])
        for r in rows
    ]


DESTINATION = "book/contents/chapters/09-transfer/images/fig-ch09-mlperf-latency-contract"
TEXT_WIDTH_IN = 126 / 25.4  # the canvas is the printed width, so font sizes are printed sizes
TITLE, LABEL, TICK = 7.5, 7.2, 7.05
DOT_PT = 3.7  # smallest distance between two dots, in points


def stack(values, points_per_unit):
    """Vertical offsets, in points, that keep dots at least DOT_PT apart in one strip."""
    placed = []
    for v in sorted(values):
        x = v * points_per_unit
        levels = sorted((k * DOT_PT / 2 * s for k in range(80) for s in (1, -1)), key=lambda y: (abs(y), y))
        y = next(c for c in levels if all(np.hypot(x - px, c - py) >= DOT_PT for px, py in placed))
        placed.append((x, y))
    return [y for _, y in placed]


def draw(*stems):
    """Draw the figure from paired_throughput.csv: one dot per pair, none on top of another."""
    with (HERE / "paired_throughput.csv").open(encoding="utf-8") as handle:
        saved = list(csv.DictReader(handle))
    apply_style()
    fig, (left, right) = plt.subplots(
        1, 2, figsize=(TEXT_WIDTH_IN, 2.95), gridspec_kw={"width_ratios": [1, 1.62]}
    )
    fig.subplots_adjust(left=0.105, right=0.985, top=0.925, bottom=0.235, wspace=0.62)

    for i, field in enumerate(("ttft", "tpot")):
        for dy, condition, role, hatch in (
            (-0.16, "standard", "workload", ""), (0.16, "interactive", "constraints", "////"),
        ):
            targets = {float(r[f"{condition}_{field}_ms"]) for r in saved}
            assert len(targets) == 1
            value = targets.pop()
            left.barh(
                i + dy, value, height=0.28, color=COLORS[role], hatch=hatch, edgecolor=COLORS["ink"],
                linewidth=0.4, label=condition.capitalize() if i == 0 else None, zorder=3,
            )
            left.text(value + 60, i + dy, f"{value:,.0f}", va="center", fontsize=TICK, color=COLORS["ink"])
    left.set_yticks([0, 1], ["First\ntoken", "Each\nlater\ntoken"])
    left.set_ylim(1.6, -0.6)
    left.set_xlim(0, 2700)
    left.set_xticks([0, 1000, 2000], ["0", "1,000", "2,000"])
    left.set_xlabel("Latency target (ms)", fontsize=LABEL)
    left.set_title("(a) Latency targets", fontsize=TITLE)

    right.set_xlim(0, 1.06)
    fig.canvas.draw()
    box = right.get_window_extent()
    width, height = (side * 72 / fig.dpi for side in (box.width, box.height))
    right.set_ylim(height, 0)  # the vertical axis counts points
    strips = {}
    for family in FAMILIES:
        values = sorted(float(r["interactive_fraction"]) for r in saved if r["family"] == family)
        strips[family] = (values, stack(values, width / 1.06))
    tall = {f: max(o) - min(o) for f, (_, o) in strips.items()}
    tick_pt = 7.0  # room above each strip for its median tick
    gap = (height - sum(tall.values())) / len(FAMILIES)
    centers, top = [], 0.0
    for i, (family, (values, offsets)) in enumerate(strips.items()):
        low = top + gap / 2 + tick_pt / 2
        center = low - min(offsets)
        right.scatter(
            values, [center + o for o in offsets], s=8.5, color=COLORS["workload"], linewidth=0,
            label="One pair of submissions" if i == 0 else None, zorder=3,
        )
        # The median tick lies above the strip, so it covers no dot.
        right.plot(
            [np.median(values)] * 2, [low - 3 - tick_pt, low - 3], color=COLORS["ink"], lw=1.2, zorder=4,
        )
        centers.append(center)
        top += gap + tall[family]
    right.scatter([], [], marker="|", s=45, color=COLORS["ink"], linewidth=1.2, label="Group median")
    right.axvline(1, color=COLORS["muted"], lw=0.8, ls="--")
    right.set_yticks(centers, [f"{f.replace('-', ' ')}\n(n = {len(strips[f][0])})" for f in FAMILIES])
    right.xaxis.set_major_formatter(PercentFormatter(1))
    right.set_xticks(np.linspace(0, 1, 5))
    right.set_xlabel("Interactive / Standard throughput", fontsize=LABEL)
    right.set_title("(b) Interactive share of throughput", fontsize=TITLE)
    for ax, x, columns in ((left, 0.36, 2), (right, 0.42, 2)):
        ax.legend(
            loc="upper center", bbox_to_anchor=(x, -0.215), ncol=columns, frameon=False,
            fontsize=TICK, columnspacing=1.0, handlelength=1.5, handletextpad=0.4,
        )
        ax.tick_params(labelsize=TICK, pad=2)
        ax.grid(axis="x", color=COLORS["grid"], lw=0.5, zorder=0)
        ax.grid(axis="y", visible=False)
        ax.tick_params(axis="y", length=0)
    for stem in stems:
        save_figure_bundle(fig, stem, bbox_inches=None)
    plt.close(fig)
    print("dots", sum(len(v) for v, _ in strips.values()), "of", len(saved), "pairs;", {f: len(v) for f, (v, _) in strips.items()})


def main():
    manifest = verify_sources(HERE, allow_missing_gitignored=True)
    raw_summary = HERE / "raw/summary_results.json"
    if raw_summary.exists():
        pairs, unpaired = select_pairs(json.loads(raw_summary.read_text()))
        assert pairs == json.loads((HERE / "selected_pairs.json").read_text())
        assert unpaired == manifest["unpaired_systems"]
        assert filter_counts(json.loads(raw_summary.read_text())) == manifest["filter_counts"]
    else:
        pairs = json.loads((HERE / "selected_pairs.json").read_text())
    rows = []
    for pair in pairs:
        data = {}
        for condition, model in [
            ("standard", "llama2-70b-99"),
            ("interactive", "llama2-70b-interactive-99"),
        ]:
            r = pair[model]
            source = (
                "raw/" + r["Location"] + "/performance/run_1/mlperf_log_summary.txt"
            )
            text = (HERE / source).read_text()
            assert re.search(r"Result is\s*:\s*VALID\s*$", text, re.M)
            assert "Performance constraints satisfied : Yes" in text
            throughput = number(text, "Completed tokens per second")
            assert abs(throughput - r["Performance_Result"]) <= max(
                0.006, throughput * 5e-6
            ), (source, throughput, r["Performance_Result"])
            data[condition + "_tokens_per_s"] = throughput
            data[condition + "_ttft_ms"] = number(text, "ttft_latency (ns)") / 1e6
            data[condition + "_tpot_ms"] = number(text, "tpot_latency (ns)") / 1e6
            data[condition + "_target_qps"] = number(text, "target_qps")
            for field, label in (
                ("ttft", "first token latency"),
                ("tpot", "time to output token"),
            ):
                p99 = number(text, f"99.00 percentile {label} (ns)")
                data[f"{condition}_{field}_p99_ns"] = p99
                data[f"{condition}_{field}_p99_share"] = p99 / number(
                    text, f"{field}_latency (ns)"
                )
            data[condition + "_source"] = source
            data[condition + "_published_tokens_per_s"] = r["Performance_Result"]
        standard = pair["llama2-70b-99"]
        accelerator = standard["Accelerator"]
        family = next(x for x in FAMILIES if x in accelerator)
        system = json.loads(
            (
                HERE
                / f"raw/closed/{standard['Submitter']}/systems/{standard['Platform']}.json"
            ).read_text()
        )
        assert int(system["accelerators_per_node"]) == 8
        data.update(
            {
                "submitter": standard["Submitter"],
                "platform": standard["Platform"],
                "system_id": standard["ID"],
                "accelerator": accelerator,
                "family": family,
                "precision": standard["weight_data_types"],
                "software": standard["Software"],
                "interactive_fraction": data["interactive_tokens_per_s"]
                / data["standard_tokens_per_s"],
                "target_qps_ratio": data["interactive_target_qps"]
                / data["standard_target_qps"],
            }
        )
        assert (
            data["standard_ttft_ms"],
            data["standard_tpot_ms"],
            data["interactive_ttft_ms"],
            data["interactive_tpot_ms"],
        ) == (2000, 200, 450, 40)
        rows.append(data)
    assert len(rows) == manifest["eligible_pairs"]
    with (HERE / "paired_throughput.csv").open("w") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    ratios = [r["interactive_fraction"] for r in rows]
    targets = [r["target_qps_ratio"] for r in rows]
    interactive_targets = collections.Counter(r["interactive_target_qps"] for r in rows)
    standard_shares = bound_shares(rows, "standard")
    interactive_shares = bound_shares(rows, "interactive")
    summary = {
        "pairs": len(rows),
        "raw_logs": 2 * len(rows),
        "minimum_interactive_fraction": min(ratios),
        "median_interactive_fraction": float(np.median(ratios)),
        "maximum_interactive_fraction": max(ratios),
        "family_fractions": {
            family: sorted(
                r["interactive_fraction"] for r in rows if r["family"] == family
            )
            for family in FAMILIES
        },
        "largest_shared_operating_point": shared_operating_point(rows),
        "target_rate_tracking": {
            "largest_deviation_from_target_ratio": max(
                abs(f / t - 1) for f, t in zip(ratios, targets)
            ),
            "correlation_with_target_ratio": float(np.corrcoef(ratios, targets)[0, 1]),
            "median_target_ratio": float(np.median(targets)),
            "most_common_interactive_target_qps": interactive_targets.most_common(1)[0][0],
            "pairs_at_most_common_interactive_target": interactive_targets.most_common(1)[0][1],
        },
        "latency_bound_share": {
            "standard_minimum": min(standard_shares),
            "standard_maximum": max(standard_shares),
            "interactive_minimum": min(interactive_shares),
            "interactive_maximum": max(interactive_shares),
            "logs_at_or_over_a_bound": sum(
                s >= 1 for s in standard_shares + interactive_shares
            ),
        },
        "standard_logs_against_interactive_bounds": {
            "minimum_ttft_p99_ms": min(r["standard_ttft_p99_ns"] for r in rows) / 1e6,
            "minimum_tpot_p99_ms": min(r["standard_tpot_p99_ns"] for r in rows) / 1e6,
            "logs_meeting_both": sum(
                r["standard_ttft_p99_ns"] / 1e6 <= r["interactive_ttft_ms"]
                and r["standard_tpot_p99_ns"] / 1e6 <= r["interactive_tpot_ms"]
                for r in rows
            ),
        },
        "power_measured_pairs": sum(
            pair["llama2-70b-99"]["has_power"] for pair in pairs
        ),
        "filter_counts": manifest["filter_counts"],
        "latency_contract_ms": {k: rows[0][k] for k in rows[0] if k.endswith("_ms")},
    }
    (HERE / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    draw(HERE / "figure", ROOT / DESTINATION)
    record_build(
        HERE,
        {
            "source_files_hash_verified": len(manifest["files"]),
            "run_logs_valid": 2 * len(rows),
            "published_summary_agrees_with_logs_to_published_precision": True,
            "matching_latency_contracts": True,
            "systems_with_eight_accelerators": len(rows),
        },
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--draw"]:
        draw(Path(sys.argv[2]) / Path(DESTINATION).name)
    else:
        main()

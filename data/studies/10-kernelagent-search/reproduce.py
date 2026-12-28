#!/usr/bin/env python3
"""Recompute the published timing series. No network or GPU required.

    python3 reproduce.py                 recompute every output and draw the figure
    python3 reproduce.py --draw OUT_DIR  draw the figure from the retained timings.csv only
"""
import collections
import csv
import difflib
import json
from pathlib import Path
import re
import sys
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE.parent))
from book._python.plots import COLORS, apply_style, save_figure_bundle
from evidence_bundle import verify_sources, record_build

LABELS = {
    "04": "Matrix–vector",
    "36": "RMSNorm",
    "43": "MaxPool 3D",
    "77": "Transposed conv. 3D",
    "82": "Depthwise conv. 2D",
}

ATTEMPT = re.compile(r"^#### Attempt \d+ \(Worker \d+\) \[(.*?)\]\s*$", re.M)
PERFORMANCE = re.compile(r"\*\*Performance\*\*:\s*([\d.]+)ms → ([\d.]+)ms")
TOKEN = re.compile(r"\w+|[^\s\w]")


def final_kernel_match(problem):
    """Find the round whose kept kernel the source's final kernel matches.

    Token comparison ignores reformatting. The lowest recorded time need not
    belong to this kernel, so the two are reported separately.
    """
    final = TOKEN.findall(
        (problem / "optimized_kernel_beam_search.py").read_text(encoding="utf-8")
    )
    scores = {}
    for round_ in range(1, 9):
        path = problem / f"optimization_trace/round_{round_}/kernel.py"
        kernel = TOKEN.findall(path.read_text(encoding="utf-8"))
        scores[round_] = difflib.SequenceMatcher(
            None, kernel, final, autojunk=False
        ).ratio()
    return max(scores, key=scores.get), max(scores.values())


def read_attempts(problem, label, records):
    """Recover each round's four attempts from the history in later prompts.

    A round's attempts first appear in the prompt of the next round, so Round 8
    has none. The prompts also carry one older attempt forward, hence the count
    of first appearances. An attempt that failed verification has no timing.
    """
    rows = []
    seen = collections.Counter()
    for prompt_round in range(2, 9):
        path = problem / f"optimization_trace/round_{prompt_round}/opt_prompt.txt"
        text = path.read_text(encoding="utf-8")
        heads = list(ATTEMPT.finditer(text))
        found = collections.Counter()
        for head, after in zip(heads, heads[1:] + [None]):
            body = text[head.end() : after.start() if after else len(text)]
            timing = PERFORMANCE.search(body.split("#### Round", 1)[0])
            found[(head.group(1), *(timing.groups() if timing else ("", "")))] += 1
        fresh = found - seen
        assert sum(fresh.values()) == 4, (path, fresh)
        seen = found
        for (status, baseline, time_ms), count in fresh.items():
            rows.extend(
                {
                    "problem": problem.name,
                    "label": label,
                    "round": prompt_round - 1,
                    "status": status,
                    "baseline_ms": baseline,
                    "time_ms": time_ms,
                    "source_path": str(path.relative_to(HERE)),
                }
                for _ in range(count)
            )
    for round_ in range(1, 8):
        times = [
            float(a["time_ms"])
            for a in rows
            if a["round"] == round_ and a["time_ms"]
        ]
        # History text keeps four decimals, so compare at that precision.
        assert round(records[round_ - 1], 4) == min(times), (problem.name, round_)
    return rows


DESTINATION = (
    "book/contents/chapters/03-lifecycle/images/fig-ch03-kernelagent-search-trajectories"
)
TEXT_WIDTH_IN = 126 / 25.4  # the canvas is the printed width, so font sizes are printed sizes
TITLE, LABEL, TICK = 7.5, 7.2, 7.1


def draw(*stems):
    """Draw the figure from timings.csv. In panel (b) the round-1 values are all 1 by definition."""
    with (HERE / "timings.csv").open(encoding="utf-8") as f:
        table = [
            {**r, "round": int(r["round"]), **{k: float(r[k]) for k in (
                "time_ms", "lowest_recorded_ms", "lowest_relative_to_round_1")}}
            for r in csv.DictReader(f)
        ]
    problems = sorted({r["problem"] for r in table})
    groups = {p: [r for r in table if r["problem"] == p] for p in problems}
    rounds = range(1, 9)
    assert all([r["round"] for r in g] == list(rounds) for g in groups.values())
    apply_style()
    fig, (left, right) = plt.subplots(1, 2, figsize=(TEXT_WIDTH_IN, 2.8))
    fig.subplots_adjust(left=0.075, right=0.99, top=0.92, bottom=0.35, wspace=0.27)

    group = groups[problems[0]]
    left.step(
        rounds, [r["lowest_recorded_ms"] for r in group], where="post",
        color=COLORS["evidence"], lw=1.7, label="Lowest recorded so far", zorder=3,
    )
    # The round's own values lie above the step, so shared lows stay visible.
    left.plot(
        rounds, [r["time_ms"] for r in group], "--", color=COLORS["methods"], lw=1.0, zorder=4
    )
    left.plot(
        rounds, [r["time_ms"] for r in group], "o", color=COLORS["methods"], ms=4.2,
        mec="white", mew=0.7, zorder=5,
    )
    left.plot([], [], "o--", color=COLORS["methods"], lw=1.0, ms=3.6, label="Round's best kernel")
    left.set_ylabel("Recorded kernel time (ms)", fontsize=LABEL)
    left.set_title("(a) Matrix–vector multiplication", fontsize=TITLE)
    left.set_ylim(0, 10.3)

    roles = ["workload", "designspace", "methods", "decision", "evidence"]
    for p, role, marker in zip(problems, roles, ["o", "s", "^", "D", "v"]):
        values = [r["lowest_relative_to_round_1"] for r in groups[p]]
        assert values[0] == 1
        right.step(rounds, values, where="post", color=COLORS[role], lw=1.2, zorder=3)
        right.plot(rounds[1:], values[1:], marker, color=COLORS[role], ms=3.2, mew=0, zorder=4)
        right.plot(
            [], [], marker=marker, color=COLORS[role], lw=1.2, ms=3.2, label=groups[p][0]["label"]
        )
    right.plot([1], [1], "o", ms=5.0, mfc="white", mec=COLORS["ink"], mew=0.9, zorder=5)
    right.annotate(
        "All operators start here", (1, 1), xytext=(0.8, 1.115), fontsize=TICK,
        color=COLORS["ink"], ha="left", va="center",
    )
    right.set_ylabel("Lowest time / Round 1 time", fontsize=LABEL)
    right.set_title("(b) Lowest time relative to Round 1", fontsize=TITLE)
    right.set_ylim(0, 1.19)
    right.set_yticks(np.linspace(0, 1, 6))
    left.legend(loc="upper center", bbox_to_anchor=(0.46, -0.24), fontsize=TICK)
    right.legend(
        loc="upper center", bbox_to_anchor=(0.42, -0.24), ncol=2, fontsize=TICK,
        columnspacing=1.0, handlelength=1.7, handletextpad=0.5,
    )
    for ax in (left, right):
        ax.set_xlabel("Optimization round", fontsize=LABEL, labelpad=2)
        ax.set_xticks(rounds)
        ax.set_xlim(0.7, 8.3)
        ax.tick_params(labelsize=TICK, length=2.5, pad=2)
        ax.grid(axis="y", color=COLORS["grid"], lw=0.5)
    for stem in stems:
        save_figure_bundle(fig, stem, bbox_inches=None)
    plt.close(fig)
    print("rows", len(table), "drawn in (a)", len(group), "in (b)", sum(map(len, groups.values())))


def main():
    manifest = verify_sources(HERE)
    rows, summaries, attempts = [], [], []
    for problem in sorted((HERE / "raw").iterdir()):
        if not problem.is_dir():
            continue
        records = sorted(
            problem.glob("optimization_trace/round_*/benchmark_results.json")
        )
        assert len(records) == 8
        lowest = float("inf")
        parameters = None
        group = []
        for f in records:
            j = json.loads(f.read_text())
            params = {k: j[k] for k in ("size", "device", "dtype", "warmup", "repeat")}
            parameters = parameters or params
            assert params == parameters
            assert len(j["kernels"]) == 1
            value = next(iter(j["kernels"].values()))
            latency = value["time_ms"]
            assert np.isfinite(latency) and latency > 0
            lowest = min(lowest, latency)
            row = {
                "problem": problem.name,
                "label": LABELS[problem.name[:2]],
                "round": int(f.parent.name.split("_")[1]),
                "time_ms": latency,
                "lowest_recorded_ms": lowest,
                "source_path": str(f.relative_to(HERE)),
                "reported_worker_path": value["path"],
                **params,
            }
            group.append(row)
        assert [r["round"] for r in group] == list(range(1, 9))
        for r in group:
            r["lowest_relative_to_round_1"] = r["lowest_recorded_ms"] / group[0]["time_ms"]
        rows.extend(group)
        task_attempts = read_attempts(
            problem, group[0]["label"], [r["time_ms"] for r in group]
        )
        attempts.extend(task_attempts)
        starts = [
            float(a["baseline_ms"])
            for a in task_attempts
            if a["round"] == 1 and a["baseline_ms"]
        ]
        best_row = min(group, key=lambda r: r["time_ms"])
        final_round, final_similarity = final_kernel_match(problem)
        summaries.append(
            {
                "problem": problem.name,
                "label": group[0]["label"],
                "first_ms": group[0]["time_ms"],
                "best_ms": best_row["time_ms"],
                "best_round": best_row["round"],
                "first_over_best": group[0]["time_ms"] / best_row["time_ms"],
                "rounds_above_previous_best": sum(
                    group[i]["time_ms"] > group[i - 1]["lowest_recorded_ms"]
                    for i in range(1, 8)
                ),
                "round_1_starting_times_ms": starts,
                "round_1_start_spread": max(starts) / min(starts),
                "final_kernel_round": final_round,
                "final_kernel_token_similarity": final_similarity,
                "final_kernel_round_ms": group[final_round - 1]["time_ms"],
            }
        )
    assert len(rows) == 40 and len(summaries) == 5
    with (HERE / "timings.csv").open("w") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    with (HERE / "attempts.csv").open("w") as f:
        writer = csv.DictWriter(f, fieldnames=list(attempts[0]))
        writer.writeheader()
        writer.writerows(attempts)
    (HERE / "summary.json").write_text(json.dumps(summaries, indent=2) + "\n")
    # Keep the README cross-check separate; never substitute these narrative values.
    readme = (HERE / "raw/README.md").read_text()
    reported = re.findall(r"Best: round (\d+) — \*\*([\d.]+)ms\*\*", readme)
    assert len(reported) == 5
    disagreements = []
    for row, (rnd, value) in zip(summaries, reported):
        disagreements.append(
            {
                **row,
                "readme_best_ms": float(value),
                "readme_best_round": int(rnd),
                "relative_difference_percent": 100
                * (row["best_ms"] / float(value) - 1),
                "matches_readme_to_three_decimals": round(row["best_ms"], 3)
                == float(value),
            }
        )
    (HERE / "readme_crosscheck.json").write_text(
        json.dumps(disagreements, indent=2) + "\n"
    )
    draw(HERE / "figure", ROOT / DESTINATION)
    record_build(
        HERE,
        {
            "source_files_hash_verified": len(manifest["files"]),
            "timings": 40,
            "history_attempts": len(attempts),
            "history_attempts_without_timing": sum(
                not a["time_ms"] for a in attempts
            ),
            "rounds_where_plotted_record_is_fastest_timed_attempt": len(
                {(a["problem"], a["round"]) for a in attempts}
            ),
            "rounds_per_task": 8,
            "constant_reported_parameters_within_task": True,
            "readme_disagreements": [
                x["label"]
                for x in disagreements
                if not x["matches_readme_to_three_decimals"]
            ],
        },
    )
    print(json.dumps(summaries, indent=2))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--draw"]:
        draw(Path(sys.argv[2]) / Path(DESTINATION).name)
    else:
        main()

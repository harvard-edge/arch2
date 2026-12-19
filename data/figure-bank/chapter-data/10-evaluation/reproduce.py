"""Rebuild the HWMCC bit-level time-to-certified-result figure from archived CSVs."""

import argparse
import bisect
import csv
import hashlib
import itertools
import json
import math
import os
import platform
import subprocess
import sys
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
SOURCES = json.loads((HERE / "sources.json").read_text())
SOLVE = "hwmcc24_results_aiger.csv"
CHECK = "hwmcc24_results_aiger_cert.csv"
CONCLUSIVE = {"sat", "unsat"}
STATUSES = CONCLUSIVE | {"unknown", "none"}
# The competition's solver cap. Here the team's elapsed-time accounting also includes validation.
BUDGET = 60 * 60
MILESTONES = (1, 10, 60, 600, BUDGET)
EPOCH = "1738195200"
os.environ["SOURCE_DATE_EPOCH"] = EPOCH
os.environ["MPLBACKEND"] = "Agg"
sys.path.insert(0, str(REPO / "book"))

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.lines import Line2D
from _python.plots import COLORS, apply_style


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        output = csv.DictWriter(stream, fieldnames=rows[0].keys(), lineterminator="\n")
        output.writeheader()
        output.writerows(rows)


def read_runs(name):
    path = HERE / "raw" / name
    source = SOURCES["inputs"][name]
    if not path.exists():
        with urllib.request.urlopen(source["url"], timeout=90) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != source["sha256"]:
            raise ValueError(f"Downloaded bytes differ from release: {name}")
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(data)
    if digest(path) != source["sha256"]:
        raise ValueError(f"Raw SHA-256 mismatch: {name}")
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != ["benchmark", "solver", "result", "time_real", "time_cpu", "memory"]:
            raise ValueError(f"Unrecognized columns in {name}")
        runs = {}
        for row in reader:
            key = row["solver"], row["benchmark"]
            elapsed = Decimal(row["time_real"])
            if key in runs or not all(key) or row["result"] not in STATUSES:
                raise ValueError(f"Invalid key or status in {name}: {key}")
            if not elapsed.is_finite() or elapsed <= 0:
                raise ValueError(f"Invalid elapsed time in {name}: {key}")
            runs[key] = row
    return runs


def derive():
    solver = read_runs(SOLVE)
    validator = read_runs(CHECK)
    engines = sorted({engine for engine, _ in solver})
    tasks = sorted({task for _, task in solver})
    keys = set(itertools.product(engines, tasks))
    if set(solver) != keys or set(validator) != keys:
        raise ValueError("Incomplete paired assignments; inspect missing cells before reporting")

    tasks_rows, summaries, milestones, events = [], [], [], []
    for engine in engines:
        solved_by = []
        checked_by = []
        dispositions = Counter()
        for task in tasks:
            run = solver[engine, task]
            check = validator[engine, task]
            is_certified = check["result"] in CONCLUSIVE
            if is_certified and check["result"] != run["result"]:
                raise ValueError(f"Certified polarity mismatch: {(engine, task)}")
            solve_time = Decimal(run["time_real"])
            check_time = Decimal(check["time_real"])
            active_time = solve_time + check_time
            if is_certified:
                solved_by.append(solve_time)
                checked_by.append(active_time)
            dispositions["solver_" + run["result"]] += 1
            dispositions["validator_" + check["result"]] += 1
            tasks_rows.append({
                "engine": engine, "instance": task, "solver_status": run["result"],
                "validator_status": check["result"], "solver_wall_s": solve_time,
                "validator_wall_s": check_time, "certified": int(is_certified),
                "active_s_to_certified_verdict": active_time if is_certified else "",
            })
        n = len(tasks)
        solved_by.sort()
        checked_by.sort()
        for limit in MILESTONES:
            solved = bisect.bisect_right(solved_by, limit)
            checked = bisect.bisect_right(checked_by, limit)
            milestones.append({
                "engine": engine, "budget_s": limit, "assigned_instances": n,
                "eventually_certified_solver_return_by_budget": solved,
                "solve_and_validate_by_budget": checked,
                "additional_certified_returns_still_waiting_for_check": solved - checked,
                "solve_and_validate_percent": f"{100 * checked / n:.2f}",
            })
        for cutoff in sorted(set(solved_by + checked_by + [Decimal(BUDGET)])):
            if cutoff > BUDGET:
                break
            events.append({
                "engine": engine, "active_wall_s": cutoff, "assigned_instances": n,
                "solver_return_eventually_certified": bisect.bisect_right(solved_by, cutoff),
                "solve_and_validate": bisect.bisect_right(checked_by, cutoff),
            })
        summaries.append({
            "engine": engine, "assigned_instances": n,
            **{f"{stage}_{status}": dispositions[f"{stage}_{status}"]
               for stage in ("solver", "validator") for status in sorted(STATUSES)},
            "missing_solver_rows": 0, "missing_validator_rows": 0,
            "certified_by_combined_budget": bisect.bisect_right(checked_by, BUDGET),
            "certified_after_combined_budget": len(checked_by) - bisect.bisect_right(checked_by, BUDGET),
        })
    return tasks_rows, summaries, milestones, events


def draw(events_csv, summaries_csv, destination):
    with events_csv.open(newline="") as source:
        events = list(csv.DictReader(source))
    with summaries_csv.open(newline="") as source:
        summaries = list(csv.DictReader(source))
    apply_style()
    mpl.rcParams["svg.hashsalt"] = "arch2-hwmcc24-certified-budget"
    columns = 3
    rows = math.ceil(len(summaries) / columns)
    fig, axes = plt.subplots(rows, columns, figsize=(6.35, 4.25), sharex=True, sharey=True)
    fig.subplots_adjust(left=.089, bottom=.12, right=.982, top=.884, hspace=.56, wspace=.20)
    min_x = 10 ** math.floor(math.log10(min(float(row["active_wall_s"]) for row in events)))
    for summary, axis in zip(summaries, axes.flat, strict=True):
        engine = summary["engine"]
        n = int(summary["assigned_instances"])
        data = [row for row in events if row["engine"] == engine]
        xs = [min_x, *(float(row["active_wall_s"]) for row in data)]
        ys_solver = [0, *(100 * int(row["solver_return_eventually_certified"]) / n for row in data)]
        ys_both = [0, *(100 * int(row["solve_and_validate"]) / n for row in data)]
        axis.fill_between(xs, ys_both, ys_solver, step="post", color=COLORS["evidence_tint"], lw=0)
        axis.step(xs, ys_solver, where="post", lw=1.0, ls="--", color=COLORS["muted"])
        axis.step(xs, ys_both, where="post", lw=1.25, color=COLORS["evidence_ink"])
        axis.set_title(engine, loc="left", pad=2)
        axis.set_title(f'{summary["certified_by_combined_budget"]}/{n}', loc="right",
                       fontsize=6, fontweight="normal", color=COLORS["evidence_ink"], pad=2)
        axis.set_xscale("log")
        axis.set_xlim(min_x, BUDGET * 1.12)
        axis.set_ylim(0, 100)
        axis.set_yticks([0, 25, 50, 75, 100])
        axis.set_xticks([.1, 1, 10, 60, 600, BUDGET],
                        labels=["0.1 s", "1 s", "10 s", "1 m", "10 m", "1 h"])
        axis.minorticks_off()
        axis.grid(axis="y", color=COLORS["row"], lw=.5)
        axis.set_axisbelow(True)
        axis.tick_params(length=2, pad=2)
    fig.text(.014, .49, "Assigned properties with a verdict (%)", va="center",
             rotation="vertical", fontsize=7)
    fig.supxlabel("Active wall time per property (log scale)", y=.022, fontsize=7)
    handles = [Line2D([], [], color=COLORS["muted"], ls="--", lw=1,
                      label="Solver return (later certified)"),
               Line2D([], [], color=COLORS["evidence_ink"], lw=1.25,
                      label="Solver return + completed certificate check")]
    fig.legend(handles=handles, loc="upper center", ncol=2, bbox_to_anchor=(.52, .996),
               fontsize=6.5, columnspacing=2.4)
    for ext in ("svg", "pdf", "png"):
        fig.savefig(destination / f"certified-coverage.{ext}", dpi=300, bbox_inches="tight",
                    pad_inches=.045, facecolor="white")
    plt.close(fig)


def git(*args):
    return subprocess.check_output(["git", "-C", str(REPO), *args], text=True).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=HERE)
    out = parser.parse_args().out.resolve()
    start = now()
    dirty = git("status", "--porcelain=v1", "--untracked-files=normal")
    tables = out / "derived"
    figures = out / "figure"
    tables.mkdir(exist_ok=True, parents=True)
    figures.mkdir(exist_ok=True, parents=True)
    tasks, summaries, milestones, events = derive()
    for name, rows in [("paired-runs", tasks), ("dispositions", summaries),
                       ("milestones", milestones), ("events", events)]:
        write_csv(tables / f"{name}.csv", rows)
    pooled = []
    for budget in MILESTONES:
        at_budget = [row for row in milestones if row["budget_s"] == budget]
        pooled.append({"budget_s": budget, **{
            field: sum(row[field] for row in at_budget) for field in (
                "assigned_instances", "eventually_certified_solver_return_by_budget",
                "solve_and_validate_by_budget", "additional_certified_returns_still_waiting_for_check")
        }})
    write_csv(tables / "all-engine-milestones.csv", pooled)
    draw(tables / "events.csv", tables / "dispositions.csv", figures)
    font = Path(font_manager.findfont(font_manager.FontProperties(family=["sans-serif"])))
    manifest = {
        "evidence_class": "Measured by HWMCC organizers, derived from reported per-pair runs",
        "base_commit": git("rev-parse", "HEAD"), "branch": git("branch", "--show-current"),
        "git_dirty_at_start": bool(dirty), "git_status_at_start": dirty.splitlines(),
        "started_utc": start, "finished_utc": now(), "command_from_package": "python3 reproduce.py",
        "isolated_rerun_from_package": "python3 reproduce.py --out <empty-directory>",
        "seeds": "No randomized analysis or plotting. Upstream measurement seeds are unspecified.",
        "spec_sha256": digest(HERE / "SPEC.md"),
        "script_sha256": digest(Path(__file__)),
        "sources_sha256": digest(HERE / "sources.json"),
        "attempt_log": "attempts.json", "original_sources": SOURCES,
        "raw_sha256": {f: digest(HERE / "raw" / f) for f in SOURCES["inputs"]},
        "local_environment": {"python": sys.version, "matplotlib": mpl.__version__,
            "platform": platform.platform(), "arch": platform.machine(), "processor": platform.processor(),
            "font": font.name, "font_sha256": digest(font), "backend": mpl.get_backend(),
            "source_date_epoch": EPOCH, "svg_hashsalt": mpl.rcParams["svg.hashsalt"]},
        "style_sha256": {p: digest(REPO / p) for p in ["book/_python/plots.py", "book/_styles/arch2.mplstyle"]},
        "output_sha256": {str(p.relative_to(out)): digest(p) for directory in (tables, figures)
                          for p in sorted(directory.iterdir()) if p.is_file()},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    print(f"{len(summaries)} engines, {len(tasks)} paired run records, {len(events)} time thresholds.")


if __name__ == "__main__":
    main()

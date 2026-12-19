"""Recount certified HWMCC 2024 outcomes from the two organizer run tables."""

import argparse
import csv
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import itertools
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
TABLES = HERE / "tables"
FIGURES = HERE / "figures"
SOURCE_DATE_EPOCH = "1738195200"  # Date of the v4 Zenodo release, UTC.
os.environ["SOURCE_DATE_EPOCH"] = SOURCE_DATE_EPOCH
os.environ["MPLBACKEND"] = "Agg"
sys.path.insert(0, str(ROOT / "book"))

import matplotlib as mpl
import matplotlib.font_manager as fm
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, to_rgb
import numpy as np
import PIL
from _python.plots import COLORS, apply_style

DEFINITIVE = {"sat", "unsat"}
RECORDED = DEFINITIVE | {"unknown", "none"}
STEM = "fig-ch07-second-checker"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def load_runs(path):
    records = {}
    with path.open(newline="") as source:
        for row in csv.DictReader(source):
            key = (row["benchmark"], row["solver"])
            status = row["result"]
            if key in records or status not in RECORDED:
                raise ValueError(f"Duplicate run or unknown status at {key}: {status}")
            records[key] = status
    return records


def write_table(name, rows):
    with (TABLES / name).open("w", newline="") as dest:
        writer = csv.DictWriter(dest, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read_table(name):
    with (TABLES / name).open(newline="") as source:
        return list(csv.DictReader(source))


def analyze():
    acquisition = json.loads((HERE / "acquisition.json").read_text())
    for receipt in acquisition:
        path = HERE / "raw" / receipt["file"]
        if digest(path) != receipt["sha256"]:
            raise ValueError(f"Source hash mismatch for {path.name}")
    solves = load_runs(HERE / "raw/hwmcc24_results_aiger.csv")
    checks = load_runs(HERE / "raw/hwmcc24_results_aiger_cert.csv")
    keys = solves.keys() | checks.keys()
    benchmarks = sorted({b for b, _ in keys})
    solvers = sorted({s for _, s in keys})
    instances = []
    disputed = set()
    for b in benchmarks:
        accepted = {checks[b, s] for s in solvers if checks.get((b, s)) in DEFINITIVE}
        if len(accepted) > 1:
            disputed.add(b)
        for s in solvers:
            if checks.get((b, s)) in DEFINITIVE and solves.get((b, s)) != checks[b, s]:
                raise ValueError(f"Validation result disagrees with raw solver result at {(b, s)}")
        instances.append({
            "benchmark": b,
            "certified_verdict": "conflict" if len(accepted) > 1 else next(iter(accepted), "unresolved"),
            "certified_configurations": sum(checks.get((b, s)) in DEFINITIVE for s in solvers),
            "missing_solver_rows": sum((b, s) not in solves for s in solvers),
            "missing_certificate_rows": sum((b, s) not in checks for s in solvers),
        })
    write_table("instances.csv", instances)
    # Only explicit statuses with both source records qualify for pairwise comparison.
    known, closed = {}, {}
    for s in solvers:
        known[s] = {b for b in benchmarks if (b, s) in solves and (b, s) in checks} - disputed
        closed[s] = {b for b in known[s] if checks[b, s] in DEFINITIVE}
    solver_rows = []
    for s in solvers:
        counts = Counter(checks[b, s] for b in known[s])
        solver_rows.append({
            "checker": s, "instances": len(benchmarks), "paired_records": len(known[s]),
            "certified_counterexample": counts["sat"], "certified_safe": counts["unsat"],
            "open": len(known[s] - closed[s]), "certificate_unknown": counts["unknown"],
            "certificate_none": counts["none"],
            "missing_either_record": sum((b, s) not in solves or (b, s) not in checks for b in benchmarks),
        })
    write_table("checkers.csv", solver_rows)
    pair_rows = []
    for first, second in itertools.permutations(solvers, 2):
        available = known[first] & known[second]
        open_cases = available - closed[first]
        additional = open_cases & closed[second]
        outcomes = Counter(checks[b, second] for b in additional)
        pair_rows.append({
            "first": first, "second": second, "paired_instances": len(available),
            "open_after_first": len(open_cases), "newly_certified": len(additional),
            "new_counterexample": outcomes["sat"], "new_safe": outcomes["unsat"],
            "still_open": len(open_cases - additional),
        })
    write_table("pairs.csv", pair_rows)
    statuses = Counter(row["certified_verdict"] for row in instances)
    summary = {
        "benchmarks": len(benchmarks), "configurations": len(solvers), "ordered_pairs": len(pair_rows),
        "solver_rows": len(solves), "certificate_rows": len(checks),
        "missing_solver_rows": sum(row["missing_solver_rows"] for row in instances),
        "missing_certificate_rows": sum(row["missing_certificate_rows"] for row in instances),
        "certified_safe_by_any": statuses["unsat"], "certified_counterexample_by_any": statuses["sat"],
        "no_checker_certified": statuses["unresolved"], "conflicting_certified_verdict_instances": len(disputed),
        "solver_sat_or_unsat_without_accepted_certificate": sum(
            v in DEFINITIVE and checks.get(k) not in DEFINITIVE for k, v in solves.items()
        ),
        "solver_certificate_status_cross_tab": dict(sorted(Counter(
            f"{solves.get(k, 'missing')} / {checks.get(k, 'missing')}" for k in keys
        ).items())),
    }
    (TABLES / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def plot():
    apply_style()
    mpl.rcParams["svg.hashsalt"] = STEM
    mpl.rcParams["svg.fonttype"] = "path"
    checker_rows = read_table("checkers.csv")
    checkers = [r["checker"] for r in checker_rows]
    index = {s: i for i, s in enumerate(checkers)}
    count = len(checkers)
    matrix = np.full((count, count), np.nan)
    for row in read_table("pairs.csv"):
        matrix[index[row["first"]], index[row["second"]]] = int(row["newly_certified"])
        if int(row["open_after_first"]) != int(checker_rows[index[row["first"]]]["open"]):
            raise ValueError("Row denominators differ by partner; this display requires a shared cohort.")
    dark_fill = 0.30 + 0.70 * np.array(to_rgb(COLORS["green"]))
    palette = LinearSegmentedColormap.from_list("closure", ["white", dark_fill])
    palette.set_bad(COLORS["row"])
    fig, ax = plt.subplots(figsize=(6.4, 4.45))
    ax.imshow(matrix, cmap=palette, aspect="auto", interpolation="nearest", vmin=0)
    ax.set_xticks(range(count), checkers, rotation=34, ha="right", rotation_mode="anchor")
    ax.set_yticks(range(count), [f"{r['checker']}   ({r['open']})" for r in checker_rows])
    ax.tick_params(axis="both", length=0, pad=4, labelsize=7)
    ax.set_ylabel("First checker (properties left open)", labelpad=9, fontsize=8)
    ax.set_xlabel("Second checker", labelpad=6, fontsize=8)
    ax.set_title("Additional properties with a checked proof or counterexample", loc="left", pad=8, fontsize=9)
    ax.set_xticks(np.arange(-0.5, count), minor=True)
    ax.set_yticks(np.arange(-0.5, count), minor=True)
    ax.grid(which="minor", color=COLORS["row"], linewidth=0.55)
    ax.tick_params(which="minor", bottom=False, left=False)
    for spine in ax.spines.values():
        spine.set_visible(False)
    for i, j in itertools.product(range(count), repeat=2):
        value = matrix[i, j]
        if np.isnan(value):
            label, color = "–", COLORS["muted"]
        else:
            label = str(int(value))
            color = COLORS["ink"]
        ax.text(j, i, label, ha="center", va="center", fontsize=7.4, color=color)
    fig.subplots_adjust(left=0.25, right=0.99, top=0.91, bottom=0.25)
    for extension in ("svg", "pdf", "png"):
        fig.savefig(FIGURES / f"{STEM}.{extension}", dpi=300, bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)


def make_manifest(started):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

    def entry(p):
        return {"path": os.path.relpath(p, HERE), "sha256": digest(p)}

    style_files = [ROOT / "book/_python/plots.py", ROOT / "book/_styles/arch2.mplstyle"]
    font = Path(fm.findfont(fm.FontProperties(family="sans-serif", style="normal")))
    bold_font = Path(fm.findfont(fm.FontProperties(family="sans-serif", weight="bold")))
    inputs = sorted((HERE / "raw").glob("*")) + [HERE / "spec.json", HERE / "acquisition.json"]
    outputs = sorted(TABLES.glob("*")) + sorted(FIGURES.glob("*"))
    manifest = {
        "evidence_class": "Descriptive recount of organizer-recorded solver and certificate-validation outcomes",
        "review_status_at_build": "Unaudited producer handoff",
        "release": "HWMCC 2024 Zenodo v4, 10.5281/zenodo.14775242",
        "source_files_and_transport_attempts": "acquisition.json",
        "study_attempts": "README.md#sources-and-rights",
        "command_from_package": "python3 build.py",
        "producer_command_from_package": "python3 build.py --record",
        "generated_utc": {"start": started, "finish": datetime.now(timezone.utc).isoformat()},
        "repository": {"base_commit": git("rev-parse", "HEAD"), "branch": git("branch","--show-current"),
                       "dirty": bool(git("status","--porcelain")), "package_status": git("status", "--short", "--", str(HERE.relative_to(ROOT)))},
        "determinism": {"randomness": "none", "source_date_epoch": SOURCE_DATE_EPOCH, "svg_hashsalt": STEM},
        "environment": {"python": sys.version, "platform": platform.platform(), "machine": platform.machine(),
                        "processor": platform.processor(), "matplotlib": mpl.__version__, "numpy": np.__version__,
                        "pillow": PIL.__version__, "freetype": mpl.ft2font.__freetype_version__,
                        "regular_font": entry(font), "bold_font": entry(bold_font)},
        "spec_sha256": digest(HERE / "spec.json"),
        "generator": entry(HERE / "build.py"), "style": [entry(p) for p in style_files],
        "inputs": [entry(p) for p in inputs], "outputs": [entry(p) for p in outputs],
    }
    (HERE / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true", help="Write a timestamped producer manifest.")
    args = parser.parse_args()
    started = datetime.now(timezone.utc).isoformat()
    TABLES.mkdir(exist_ok=True)
    FIGURES.mkdir(exist_ok=True)
    summary = analyze()
    plot()
    if args.record:
        make_manifest(started)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

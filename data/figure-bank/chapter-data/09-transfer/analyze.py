"""Replay archived KTT time measurements and generate an original cross-device figure."""
import csv
import gzip
import hashlib
import io
import json
import os
import platform
import statistics
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

os.environ["SOURCE_DATE_EPOCH"] = "1609459200"

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "raw"
DERIVED = ROOT / "derived"
FIGURE = ROOT / "figure"
NAMES = {"conv": "2D convolution", "coulomb": "3D Coulomb sum",
         "mtran": "Matrix transpose", "nbody": "N-body"}
DURATION = "Computation duration (us)"
RATIO = Decimal("1.01")


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def write_csv(filename, rows):
    with (DERIVED / filename).open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read_kernel(record):
    data = gzip.decompress((RAW / (record["name"] + ".gz")).read_bytes())
    if len(data) != record["bytes"] or hashlib.sha256(data).hexdigest() != record["sha256"]:
        raise ValueError(f"Upstream size or SHA256 differs for {record['name']}")
    reader = csv.DictReader(io.StringIO(data.decode("utf-8")))
    columns = reader.fieldnames
    # Hozzová et al., §1.1: uppercase columns are the CUDA tuning parameters.
    knobs = sorted(name for name in columns if name.isupper())
    if columns[:4] != ["Kernel name", DURATION, "Global size", "Local size"] or not knobs:
        raise ValueError("Unexpected KTT schema")
    timings, launches = defaultdict(list), {}
    row_count, invalid = 0, 0
    kernels = set()
    for row in reader:
        row_count += 1
        if None in row or None in row.values():
            raise ValueError(f"Incomplete CSV row in {record['name']}")
        key = tuple((k, int(row[k])) for k in knobs)
        kernels.add(row["Kernel name"])
        launch = (int(row["Global size"]), int(row["Local size"]))
        if key in launches and launches[key] != launch:
            raise ValueError("Repeated key changed launch size")
        launches[key] = launch
        try:
            duration = Decimal(row[DURATION])
        except InvalidOperation:
            duration = Decimal("NaN")
        if duration.is_finite() and duration > 0:
            timings[key].append(duration)
        else:
            invalid += 1
    if len(kernels) != 1 or not timings:
        raise ValueError("A file must describe one kernel with a valid duration")
    return ({k: statistics.median(v) for k, v in timings.items()}, launches,
            (tuple(knobs), kernels.pop()), row_count, invalid)


def key_string(key):
    return " ".join(f"{name}={val}" for name, val in key)


def run_analysis():
    receipts = json.loads((RAW / "files.json").read_text())
    files = {item["name"]: item for item in receipts}
    readme_record = files["README"]
    if digest(RAW / "upstream-README.txt") != readme_record["sha256"]:
        raise ValueError("Upstream README checksum differs")
    summary, eligible, selections = [], [], []
    for name in NAMES:
        pair = [read_kernel(files[f"{gpu}-{name}_output.csv"]) for gpu in ("1070", "2080")]
        (source, sl, schema_s, ns, bad_s), (target, tl, schema_t, nt, bad_t) = pair
        if schema_s != schema_t:
            raise ValueError("Device files differ in kernel symbol or tuning knobs")
        shared = source.keys() & target.keys()
        if any(sl[k] != tl[k] for k in shared):
            raise ValueError("Shared configuration changed its launch dimensions")
        winner = min(source, key=lambda k: (source[k], k))
        target_winner = min(target, key=lambda k: (target[k], k))
        tmin, smin = target[target_winner], source[winner]
        group = sorted(k for k, t in source.items() if t <= smin * RATIO)
        ratios = [target[k] / tmin for k in group if k in target]
        for k in group:
            eligible.append(dict(kernel=name, config=key_string(k), source_us=source[k],
                                 target_us=target.get(k), target_ratio=target[k] / tmin if k in target else None,
                                 source_winner=(k == winner)))
        for which, key in [("fastest_source", winner), ("fastest_target", target_winner)]:
            selections.append(dict(kernel=name, selected_on=which, config=key_string(key),
                                   source_us=source.get(key), target_us=target.get(key)))
        result = dict(kernel=name, symbol=schema_s[1], source_rows=ns, target_rows=nt,
                      invalid_source_rows=bad_s, invalid_target_rows=bad_t,
                      valid_source_configs=len(source), valid_target_configs=len(target),
                      common_valid=len(shared), source_only=len(source.keys()-shared),
                      target_only=len(target.keys()-shared), source_best_us=smin,
                      source_best_ties=sum(t == smin for t in source.values()),
                      target_best_ties=sum(t == tmin for t in target.values()),
                      target_best_us=tmin, inherited_target_us=target.get(winner),
                      inherited_target_ratio=target[winner] / tmin if winner in target else None,
                      near_source_configs=len(group), near_missing_target=len(group)-len(ratios),
                      near_min_target_ratio=min(ratios) if ratios else None,
                      near_max_target_ratio=max(ratios) if ratios else None)
        summary.append(result)
    write_csv("kernel-summary.csv", summary)
    write_csv("near-source-configurations.csv", eligible)
    write_csv("winning-configurations.csv", selections)


def plot():
    with (DERIVED / "kernel-summary.csv").open() as f:
        rows = list(csv.DictReader(f))
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "svg.hashsalt": "arch2-ch09-ktt-transfer-v1", "svg.fonttype": "none",
                         "pdf.fonttype": 42, "text.color": "#20252B",
                         "axes.labelcolor": "#20252B", "xtick.color": "#3E474B",
                         "ytick.color": "#20252B"})
    fig, ax = plt.subplots(figsize=(7.2, 3.35))
    fig.subplots_adjust(left=.24, right=.9, top=.78, bottom=.24)
    ax.spines[["left", "top", "right"]].set_visible(False)
    ax.spines["bottom"].set_color("#3E474B")
    ax.set_axisbelow(True)
    ax.xaxis.grid(True, color="#D5DEE3", linewidth=.65)
    ax.tick_params(axis="y", length=0, pad=8)
    ax.tick_params(axis="x", length=3)
    right = max(float(r["near_max_target_ratio"]) for r in rows if r["near_max_target_ratio"])
    span = max(right - 1, .05)
    ax.set_xlim(1 - .05 * span, right + .18 * span)
    ax.axvline(1, color="#3E474B", linewidth=1.25, linestyle="--")
    for i, row in enumerate(rows):
        if row["near_min_target_ratio"]:
            lo, hi = (float(row[k]) for k in ("near_min_target_ratio", "near_max_target_ratio"))
            ax.plot([lo, hi], [i, i], lw=3, color="#9D8ACB", solid_capstyle="butt", zorder=2)
            ax.scatter([lo, hi], [i, i], marker="|", s=58, color="#59429E", zorder=3)
        if row["inherited_target_ratio"]:
            ratio = float(row["inherited_target_ratio"])
            ax.scatter([ratio], [i], color="#59429E", s=45, zorder=4, edgecolor="white", linewidth=.8)
            ax.annotate(f"{ratio:.2f}×", (ratio, i), xytext=(0, 8), textcoords="offset points",
                        ha="center", va="bottom", fontsize=9, color="#443785")
        else:
            ax.text(1 + .02 * span, i-.15, "Source winner absent on target", fontsize=8)
    ticks = [t for t in MaxNLocator(nbins=7).tick_values(1, right + .12 * span) if 1 <= t <= ax.get_xlim()[1]]
    ax.set_xticks(sorted(set([1, *ticks])))
    ax.set_yticks(range(len(rows)), [NAMES[r["kernel"]] for r in rows])
    ax.set_ylim(len(rows) - .50, -.60)
    ax.set_xlabel("RTX 2080 time / fastest recorded RTX 2080 time", labelpad=8)
    handles = [Line2D([], [], marker="o", linestyle="", color="#59429E", label="Fastest on GTX 1070"),
               Line2D([], [], color="#9D8ACB", lw=3, label="Within 1% of fastest on GTX 1070")]
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(.52, .995), ncol=2,
               frameon=False, fontsize=9, handlelength=1.7, columnspacing=1.7)
    for ext in ("svg", "pdf", "png"):
        fig.savefig(FIGURE / ("gpu-schedule-transfer." + ext), dpi=300, bbox_inches="tight",
                    pad_inches=.12, facecolor="white")
    plt.close(fig)


def main():
    DERIVED.mkdir(exist_ok=True)
    FIGURE.mkdir(exist_ok=True)
    started = datetime.now(timezone.utc).isoformat()
    run_analysis()
    plot()
    local_inputs = [*sorted(RAW.glob("*")), ROOT / "spec.md", Path(__file__)]
    outputs = [*sorted(DERIVED.glob("*.csv")), *sorted(FIGURE.glob("gpu-schedule-transfer.*"))]
    git = lambda *args: subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()
    status = git("status", "--porcelain")
    manifest = {
        "state": "Producer run, unaudited", "start_utc": started,
        "end_utc": datetime.now(timezone.utc).isoformat(),
        "command_from_repo_root": "python3 data/figure-bank/chapter-data/09-transfer/analyze.py",
        "base_commit": git("rev-parse", "HEAD"), "branch": git("branch", "--show-current"),
        "git_dirty": bool(status), "git_porcelain_at_run": status.splitlines(),
        "generator_sha256": digest(Path(__file__)), "spec_sha256": digest(ROOT / "spec.md"),
        "environment": {"python": sys.version, "matplotlib": matplotlib.__version__,
                        "platform": platform.platform(), "machine": platform.machine(),
                        "matplotlib_backend": matplotlib.get_backend()},
        "conventions": "Deterministic. No random sampling. SOURCE_DATE_EPOCH=1609459200. SVG hash salt fixed.",
        "source_attempts": "retrieval.json",
        "inputs": {str(p.relative_to(ROOT)): digest(p) for p in local_inputs},
        "outputs": {str(p.relative_to(ROOT)): digest(p) for p in outputs},
    }
    (ROOT / "manifest.json").write_text(json.dumps(manifest, indent=2)+"\n")


if __name__ == "__main__":
    main()

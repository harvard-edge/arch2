"""Rebuild the January 2018 Backblaze paired-day field observation."""
from __future__ import annotations

import argparse
import csv
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
RAW = HERE / "raw"
TABLES = HERE / "derived"
FIG = HERE / "figure"
SOURCE = json.loads((RAW / "source.json").read_text())
FIELDS = ["date", "serial_number", "model", "failure", "smart_197_raw"]
DATES = [(date(2018, 1, 1) + timedelta(days=offset)).isoformat() for offset in range(31)]
STATES = ["positive", "zero", "missing"]


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def digest(path):
    with path.open("rb") as stream:
        from hashlib import file_digest
        return file_digest(stream, "sha256").hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def csv_table(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def observations(zipped):
    """Validate each original CSV and stream the prespecified fields to the same parser."""
    members = []
    for day in DATES:
        names = [name for name in zipped.namelist() if Path(name).name == day + ".csv"
                 and "__MACOSX" not in Path(name).parts]
        if len(names) != 1:
            raise ValueError(f"Expected one daily CSV for {day}, found {names}")
        payload = zipped.read(names[0])
        reader = csv.reader(io.StringIO(payload.decode("utf-8"), newline=""))
        header = next(reader)
        if len(header) != len(set(header)):
            raise ValueError(f"Repeated field in {names[0]}")
        indexes = [header.index(field) for field in FIELDS]

        def fields():
            for number, row in enumerate(reader, 2):
                if len(row) != len(header) or row[indexes[0]] != day:
                    raise ValueError(f"Invalid width or date in {names[0]}, row {number}")
                yield [row[i] for i in indexes]

        current = parse_day(day, fields())
        members.append({"member": names[0], "bytes": len(payload),
                        "sha256": sha256(payload).hexdigest(), "rows": len(current)})
        yield day, current
    csv_table(RAW / "members.csv", members)


def parse_day(day, records):
    observed = {}
    for _, serial, model, failure, value in records:
        if not serial or not model or failure not in {"0", "1"}:
            raise ValueError(f"Invalid drive identity or failure flag on {day}")
        if value and not (value.isascii() and value.isdigit()):
            raise ValueError(f"Invalid raw reading {value!r} on {day}")
        key = (serial, model)
        if key in observed:
            raise ValueError(f"Duplicate serial and model on {day}: {key}")
        state = "missing" if not value else ("positive" if int(value) > 0 else "zero")
        observed[key] = (int(failure), state)
    return observed


def analyze(archive):
    if archive.stat().st_size != SOURCE["bytes"] or digest(archive) != SOURCE["sha256"]:
        raise ValueError("Upstream archive differs from its committed LFS pointer")
    previous = None
    counts = Counter()
    comparisons = []
    seen = []
    with ZipFile(archive) as zipped:
        for day, current in observations(zipped):
            if previous is not None:
                daily = Counter()
                prior_failures = sum(record[0] for record in previous.values())
                unmatched = [state for key, (flag, state) in previous.items()
                             if flag == 0 and key not in current]
                for key, (prior_failed, state) in previous.items():
                    if prior_failed == 0 and key in current:
                        daily[(state, current[key][0])] += 1
                new_keys = current.keys() - previous.keys()
                paired = daily.total()
                if paired + prior_failures + len(unmatched) != len(previous):
                    raise ValueError("Prior-day denominator does not reconcile")
                comparisons.append({
                    "prior_date": seen[-1], "next_date": day, "prior_rows": len(previous),
                    "excluded_prior_failure": prior_failures,
                    "excluded_prior_unfailed_no_next_row": len(unmatched),
                    "unmatched_prior_positive": unmatched.count("positive"),
                    "unmatched_prior_zero": unmatched.count("zero"),
                    "unmatched_prior_missing": unmatched.count("missing"),
                    "eligible_paired_rows": paired, "next_rows": len(current),
                    "next_new_or_reappearing": len(new_keys),
                    "next_new_or_reappearing_failure": sum(current[key][0] for key in new_keys),
                    **{f"prior_{state}_next_{flag}": daily[state, flag]
                       for state in STATES for flag in (0, 1)}
                })
                counts.update(daily)
            seen.append(day)
            previous = current
    if seen != DATES:
        raise ValueError("Unexpected or missing dates in the daily projection")
    csv_table(TABLES / "daily-pairs.csv", comparisons)
    csv_table(TABLES / "contingency.csv", [
        {"prior_smart_197": state, "next_failure_0": counts[state, 0],
         "next_failure_1": counts[state, 1]} for state in STATES
    ])
    failures = sum(counts[state, 1] for state in STATES)
    flags = sum(counts["positive", flag] for flag in (0, 1))
    if not failures or not flags:
        raise ValueError("A prespecified denominator is empty")
    metrics = []
    for state in STATES:
        metrics.append(("recorded failures", "prior " + state, counts[state, 1], failures))
    for flag in (1, 0):
        metrics.append(("positive prior readings", "next failure " + str(flag),
                        counts["positive", flag], flags))
    csv_table(TABLES / "shares.csv", [
        {"denominator_group": group, "event": event, "numerator": n, "denominator": total,
         "percent": f"{100 * n / total:.6f}"} for group, event, n, total in metrics
    ])
    print((TABLES / "shares.csv").read_text(), end="")


def plot():
    os.environ["SOURCE_DATE_EPOCH"] = "1517356800"
    import matplotlib as mpl
    mpl.use("Agg")
    import matplotlib.pyplot as plt
    sys.path.insert(0, str(ROOT / "book"))
    from _python.plots import COLORS, apply_style
    apply_style()
    mpl.rcParams["svg.hashsalt"] = "arch2-backblaze-pending-sector"
    with (TABLES / "shares.csv").open() as stream:
        records = list(csv.DictReader(stream))
    fig, axes = plt.subplots(2, 1, figsize=(6.4, 2.45), gridspec_kw={"height_ratios": [3, 2]})
    panels = [
        ("(a)  Prior reading among next-day failure records", records[:3],
         ["Positive", "Zero", "Missing"]),
        ("(b)  Next-day status after a positive reading", records[3:],
         ["Recorded failure", "No failure flag"])
    ]
    for axis, (title, rows, labels) in zip(axes, panels):
        axis.set_title(title, loc="left", pad=6)
        axis.set_xlim(0, 102)
        axis.set_ylim(len(rows) - 0.5, -0.5)
        axis.set_axisbelow(True)
        axis.set_xticks([0, 25, 50, 75, 100], labels=["0%", "25%", "50%", "75%", "100%"])
        axis.grid(axis="x")
        axis.set_yticks(range(len(rows)), labels=labels)
        axis.tick_params(axis="both", length=0)
        for name in ["left", "bottom"]:
            axis.spines[name].set_visible(False)
        for y, row in enumerate(rows):
            pct = float(row["percent"])
            axis.barh(y, pct, height=0.46, color=COLORS["green"],
                      edgecolor=COLORS["evidence_ink"], linewidth=0.3)
            n, total = int(row["numerator"]), int(row["denominator"])
            axis.text(1.025, y, f"{pct:.1f}%   ({n:,} / {total:,})",
                      transform=axis.get_yaxis_transform(), va="center", fontsize=6.3)
        axis.margins(y=0.14)
    fig.subplots_adjust(left=0.15, right=0.73, bottom=0.12, top=0.90, hspace=1.03)
    for ext in ("svg", "pdf", "png"):
        fig.savefig(FIG / f"prior-day-pending-sectors.{ext}", dpi=300, bbox_inches="tight",
                    pad_inches=0.08)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--archive", type=Path, help="re-extract from a local upstream ZIP")
    mode.add_argument("--fetch", action="store_true", help="refetch and hash the publisher's immutable ZIP")
    args = parser.parse_args()
    start = utc()
    cache = Path(tempfile.gettempdir()) / "arch2-backblaze-b0ed11a8-2018-Q1.zip"
    if args.archive:
        archive = args.archive
    else:
        archive = cache
        if args.fetch or not archive.exists():
            with tempfile.TemporaryDirectory(dir=cache.parent) as scratch:
                download = Path(scratch) / "2018_Q1.zip"
                subprocess.run(["curl", "--fail", "--location", "--silent", "--show-error",
                                "--retry", "3", "--retry-all-errors", "--connect-timeout", "25",
                                "--output", str(download), SOURCE["immutable_archive"]], check=True)
                if digest(download) != SOURCE["sha256"]:
                    raise ValueError("Downloaded archive differs from its committed LFS pointer")
                download.replace(archive)
    analyze(archive)
    plot()
    import matplotlib as mpl
    import numpy
    import PIL
    import matplotlib.ft2font as ft
    from matplotlib import font_manager
    font = Path(font_manager.findfont(font_manager.FontProperties(family=["sans-serif"])))
    git = lambda *args: subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()
    paths = [HERE / "spec.json", Path(__file__), RAW / "source.json", RAW / "members.csv",
             ROOT / "book/_python/plots.py", ROOT / "book/_styles/arch2.mplstyle"]
    write_json(HERE / "manifest.json", {
        "status": "producer run; independent review pending", "started_utc": start, "ended_utc": utc(),
        "base": git("rev-parse", "HEAD"), "branch_at_collection": git("branch", "--show-current"),
        "worktree_dirty_including_untracked": bool(git("status", "--porcelain")),
        "tracked_changes_present": bool(git("status", "--porcelain", "--untracked-files=no")),
        "package_path": str(HERE.relative_to(ROOT)), "command": ["python3", "rebuild.py", *sys.argv[1:]],
        "full_upstream_rebuild_command": "python3 rebuild.py --fetch",
        "offline_command_with_cached_archive": "python3 rebuild.py", "source": SOURCE,
        "attempts_log": "attempts.md", "determinism": "No random sampling or stochastic steps",
        "source_date_epoch": os.environ["SOURCE_DATE_EPOCH"], "font": font.name,
        "font_sha256": digest(font), "platform": platform.platform(), "hardware": platform.machine(),
        "python": platform.python_version(), "matplotlib": mpl.__version__, "numpy": numpy.__version__,
        "pillow": PIL.__version__, "freetype": ft.__freetype_version__,
        "input_sha256": {str(p.relative_to(ROOT)): digest(p) for p in paths},
        "output_sha256": {str(p.relative_to(HERE)): digest(p)
                          for p in sorted([*TABLES.glob("*.csv"), *FIG.glob("prior-day-pending-sectors.*")])},
    })


if __name__ == "__main__":
    main()

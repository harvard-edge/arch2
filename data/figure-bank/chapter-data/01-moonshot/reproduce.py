# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["rdata==1.0.0", "matplotlib==3.10.8", "pandas==3.1.2", "numpy==2.5.5",
#                 "xarray==2026.12.0", "fonttools==4.69.1", "pillow==13.0.0"]
# ///
"""Rebuild controller latency means from versioned Warburton et al. RDS files."""
import argparse
import csv
import hashlib
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

os.environ["SOURCE_DATE_EPOCH"] = "0"
os.environ["MPLBACKEND"] = "Agg"
import matplotlib as mpl
import matplotlib.font_manager as fm
import matplotlib.pyplot as plt
import rdata

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(REPO / "book"))
from _python.plots import COLORS, apply_style

PHASES = {"sudden": "Onset", "continuous": "Midpoint"}
DEVICES = {"Index": "Valve Index", "Rift": "Oculus Rift", "Rift S": "Oculus Rift S", "Vive": "HTC Vive"}
# Acquisition protocol in Warburton et al., Procedure, and latency.R.
CAMERA_HZ = 240
OBSERVATIONS_PER_VIDEO = 40
EXPECTED_VIDEOS = set(range(1, 11))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_table(name, rows):
    path = HERE / "derived" / name
    with path.open("w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def fetch(source, cache):
    path = cache / source["name"]
    if not path.exists():
        subprocess.run(["curl", "-4fLsS", "--retry", "12", "--retry-delay", "1",
                        "--connect-timeout", "10", "--max-time", "90",
                        "--output", str(path), source["url"]], check=True)
    if path.stat().st_size != source["bytes"] or digest(path) != source["sha256"]:
        raise ValueError(f"Source integrity failure: {path.name}")
    return path


def extract(paths):
    summaries, distributions = [], []
    for path in paths:
        if path.suffix != ".Rds":
            continue
        model, hz = path.stem.rsplit("_", 1)
        device = DEVICES[model]
        data = rdata.read_rds(path)
        for key, phase in PHASES.items():
            frame = data[key]
            # Both upstream extractors number the first movements of each video.
            if set(frame.video) != EXPECTED_VIDEOS or not frame.observation.between(1, OBSERVATIONS_PER_VIDEO).all():
                raise ValueError(f"Unexpected video or movement index in {path.name}/{key}")
            if frame.duplicated(["video", "observation"]).any():
                raise ValueError(f"Duplicate video/observation in {path.name}/{key}")
            valid = frame.loc[frame["frame_difference"].notna()]
            first = "frame" if key == "sudden" else "row_num.x"
            offsets = valid["row_num.y"] - valid[first]
            if not (offsets == valid["frame_difference"]).all():
                raise ValueError(f"Frame-pair mismatch in {path.name}/{key}")
            values = [int(value) for value in offsets]
            mu = statistics.mean(values)
            s = statistics.stdev(values)
            publication_mask = [x for x in values if abs(x - mu) < 3 * s]
            scale = 1000 / CAMERA_HZ
            slots = len(EXPECTED_VIDEOS) * OBSERVATIONS_PER_VIDEO
            info = {"device": device, "display_hz": int(hz), "phase": phase}
            summaries.append(dict(info, planned_slots=slots, matched_rows=len(frame),
                                  absent=slots-len(frame), missing_value=len(frame)-len(valid),
                                  plotted_n=len(values), mean_ms=round(mu*scale, 8),
                                  publication_mask_n=len(publication_mask),
                                  publication_mask_mean_ms=round(statistics.mean(publication_mask)*scale, 8)))
            for delta, count in sorted(Counter(values).items()):
                distributions.append(dict(info, camera_frame_difference=delta, movements=count))
    write_table("means.csv", summaries)
    write_table("frame-offset-counts.csv", distributions)


def plot():
    with (HERE / "derived/means.csv").open() as source:
        rows = list(csv.DictReader(source))
    groups = sorted({(r["device"], int(r["display_hz"])) for r in rows})
    apply_style()
    mpl.rcParams.update({"svg.hashsalt": "arch2-controller-latency-v1", "font.sans-serif": ["Arial"]})
    fig, ax = plt.subplots(figsize=(4.1, 2.65))
    fig.subplots_adjust(left=0.32, right=0.98, bottom=0.19, top=0.84)
    for y, (device, hz) in enumerate(groups):
        means = {r["phase"]: float(r["mean_ms"]) for r in rows
                 if (r["device"], int(r["display_hz"])) == (device, hz)}
        ax.plot([means["Midpoint"], means["Onset"]], [y, y], color=COLORS["grid"], lw=1.6, zorder=2)
        for phase, marker, color in (("Midpoint", "o", "workload"), ("Onset", "D", "designspace")):
            ax.scatter(means[phase], y, s=22, marker=marker, color=COLORS[color], zorder=3,
                       label=(phase if y == 0 else None))
    ax.set_yticks(range(len(groups)), [f"{d}   {hz} Hz" for d, hz in groups])
    ax.set_ylim(len(groups)-0.45, -0.6)
    ax.set_xlim(0, max(float(r["mean_ms"]) for r in rows) * 1.13)
    ax.set_xlabel("Mean controller motion-to-photon latency (ms)")
    ax.set_axisbelow(True)
    ax.grid(axis="x")
    ax.tick_params(axis="y", length=0, pad=5)
    ax.spines["left"].set_visible(False)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.03), ncol=2, borderaxespad=0,
              columnspacing=1.7, handletextpad=0.45)
    for ext in ("svg", "pdf", "png"):
        fig.savefig(HERE / "figure" / f"controller-latency.{ext}", dpi=300,
                    bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Optional private cache for upstream files")
    args = parser.parse_args()
    started = datetime.now(timezone.utc).isoformat()
    sources = json.loads((HERE / "raw/sources.json").read_text())
    with tempfile.TemporaryDirectory() as tmp:
        cache = args.cache if args.cache else Path(tmp)
        cache.mkdir(exist_ok=True, parents=True)
        with ThreadPoolExecutor(max_workers=4) as pool:
            paths = list(pool.map(lambda item: fetch(item, cache), sources))
        extract(paths)
    plot()
    inputs = ["spec.json", "method-note.json", "raw/sources.json", "reproduce.py", "attempts.json"]
    outputs = sorted((HERE / "derived").glob("*.csv")) + sorted((HERE / "figure").glob("*"))
    status = subprocess.check_output(["git", "status", "--porcelain", "-u"], cwd=REPO, text=True)
    git_sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    font = Path(fm.findfont("Arial", fallback_to_default=False))
    manifest = dict(started_utc=started, ended_utc=datetime.now(timezone.utc).isoformat(),
                    evidence_class="measured by source authors; descriptive aggregation of extracted camera frame pairs",
                    command="uv run --no-project --python 3.12 reproduce.py", actual_args=sys.argv[1:],
                    git_commit=git_sha, dirty=bool(status), script_sha256=digest(Path(__file__)),
                    spec_sha256=digest(HERE/"spec.json"), seeds=None, deterministic=True,
                    hardware=platform.machine(), cpu=subprocess.check_output(["sysctl","-n","machdep.cpu.brand_string"],text=True).strip() if sys.platform=="darwin" else platform.processor(),
                    platform=platform.platform(), python=platform.python_version(),
                    versions={n: metadata.version(n) for n in ("rdata","numpy","pandas","matplotlib","xarray","pillow","fonttools")},
                    font={"name":font.name,"sha256":digest(font)}, source_date_epoch=os.environ["SOURCE_DATE_EPOCH"],
                    input_files={x:digest(HERE/x) for x in inputs},
                    upstream_sha256={s["name"]:s["sha256"] for s in sources},
                    style_sha256={x:digest(REPO/x) for x in ("book/_python/plots.py","book/_styles/arch2.mplstyle")},
                    output_sha256={str(x.relative_to(HERE)):digest(x) for x in outputs},
                    attempts_and_failed_sources="attempts.json", audit="pending independent rerun")
    (HERE / "manifest.json").write_text(json.dumps(manifest, indent=2)+"\n")


if __name__ == "__main__":
    main()

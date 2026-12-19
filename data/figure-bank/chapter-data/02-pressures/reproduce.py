"""Rebuild the sequence-allowance table and plot from the released Azure traces."""

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

os.environ["SOURCE_DATE_EPOCH"] = "0"
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import NullLocator
import matplotlib.ft2font
import numpy as np
from PIL import __version__ as pillow_version

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(REPO / "book"))
from _python.plots import COLORS

SAMPLES = {
    "Conversation": "AzureLLMInferenceTrace_conv.csv",
    "Code": "AzureLLMInferenceTrace_code.csv",
}
BUDGETS = [2**power for power in range(5, 16)]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def summarize(service, path):
    ntotal = 0
    valid = []
    dates = set()
    with path.open(newline="") as handle:
        records = csv.DictReader(handle)
        if records.fieldnames != ["TIMESTAMP", "ContextTokens", "GeneratedTokens"]:
            raise ValueError(f"Unexpected schema in {path.name}")
        for row in records:
            ntotal += 1
            dates.add(row["TIMESTAMP"].split(" ")[0])
            lengths = [row["ContextTokens"], row["GeneratedTokens"]]
            if any(value is None or not value.isascii() or not value.isdecimal() for value in lengths):
                continue
            prompt, output = map(int, lengths)
            valid.append((prompt, prompt + output))
    if not valid:
        raise ValueError(f"No eligible records in {path.name}")
    budget_rows = []
    for tokens in BUDGETS:
        input_count = sum(prompt > tokens for prompt, total in valid)
        final_count = sum(total > tokens for prompt, total in valid)
        budget_rows.append(dict(
            service=service, allowance_tokens=tokens, eligible_requests=len(valid),
            input_exceeds=input_count, completed_exceeds=final_count,
            crossing_during_generation=final_count-input_count,
            input_exceeds_pct=100 * input_count / len(valid),
            completed_exceeds_pct=100 * final_count / len(valid),
            crossing_pct=100 * (final_count - input_count) / len(valid),
        ))
    return budget_rows, dict(source_rows=ntotal, eligible_rows=len(valid),
                             excluded_rows=ntotal-len(valid), timestamp_dates=sorted(dates))


def plot(rows, directory):
    plt.rcParams.update({"svg.hashsalt": "arch2-ch02-sequence-allowance",
                         "svg.fonttype": "path", "pdf.fonttype": 42,
                         "font.family": "DejaVu Sans", "font.size": 8,
                         "text.color": COLORS["ink"], "axes.labelcolor": COLORS["ink"]})
    fig, axes = plt.subplots(1, 2, figsize=(7.15, 3.0), sharex=True, sharey=True)
    fig.subplots_adjust(left=.115, right=.975, bottom=.23, top=.76, wspace=.14)
    for ax, (service, letter) in zip(axes, zip(SAMPLES, "ab")):
        data = [row for row in rows if row["service"] == service]
        x = [int(r["allowance_tokens"]) for r in data]
        ax.axvline(1024, color=COLORS["grid"], zorder=0, lw=1.1)
        ax.plot(x, [float(r["completed_exceeds_pct"]) for r in data], color=COLORS["workload"],
                marker="o", ms=4.3, lw=1.8, label="Input + generated tokens")
        ax.plot(x, [float(r["input_exceeds_pct"]) for r in data], color=COLORS["ink"],
                marker="+", ms=4.2, ls="--", lw=1.0, label="Input tokens")
        ax.set_title(f"({letter})  {service}   ·   {int(data[0]['eligible_requests']):,} requests",
                     loc="left", fontsize=8.4, weight="bold", pad=7)
        ax.set_xscale("log", base=2)
        ax.set_xlim(BUDGETS[0]/1.7, BUDGETS[-1]*1.65)
        tick_pos = [32, 128, 1024, 8192, 32768]
        ax.set_xticks(tick_pos, [f"{v:,}" for v in tick_pos])
        ax.xaxis.set_minor_locator(NullLocator())
        ax.set_ylim(-5, 110)
        ax.set_yticks(range(0, 101, 25))
        ax.tick_params(labelsize=7, length=2.8, color=COLORS["muted"])
        ax.set_axisbelow(True)
        ax.grid(axis="y", color=COLORS["grid"], lw=.55)
        ax.spines[["right", "top"]].set_visible(False)
        ax.spines[["bottom", "left"]].set_color(COLORS["muted"])
    axes[0].set_ylabel("Requests exceeding allowance (%)", fontsize=8)
    fig.supxlabel("Per-sequence allowance (tokens)", y=.065, fontsize=8.5)
    h, labels = axes[0].get_legend_handles_labels()
    fig.legend(h[::-1], labels[::-1], ncols=2, frameon=False, loc="upper center",
               bbox_to_anchor=(.54, 1.005), fontsize=8, handlelength=3)
    for suffix in ("svg", "pdf", "png"):
        fig.savefig(directory / f"sequence-allowance.{suffix}", dpi=300,
                    bbox_inches="tight", pad_inches=.04)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=HERE)
    output = parser.parse_args().out.resolve()
    for name in ["derived", "figure"]:
        (output/name).mkdir(parents=True, exist_ok=True)
    sources = json.loads((HERE / "sources.json").read_text())
    for record in sources["inputs"]:
        if sha(HERE / record["path"]) != record["sha256"]:
            raise ValueError(f"Source checksum failed for {record['path']}")
    rows = []
    population = {}
    for service, file in SAMPLES.items():
        values, population[service] = summarize(service, HERE / "raw" / file)
        rows.extend(values)
    with (output / "derived/allowances.csv").open("w", newline="") as handle:
        table = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        table.writeheader()
        table.writerows(rows)
    (output / "derived/population.json").write_text(json.dumps(population, indent=2) + "\n")
    with (output / "derived/allowances.csv").open(newline="") as handle:
        plot(list(csv.DictReader(handle)), output / "figure")

    def git(*args):
        return subprocess.check_output(["git", "-C", str(REPO), *args], text=True).strip()

    products = sorted(p for d in ["derived", "figure"] for p in (output / d).iterdir() if p.is_file())
    palette = REPO / "book/_python/plots.py"
    manifest = dict(
        completed_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
        command="python3 reproduce.py", working_directory=str(HERE.relative_to(REPO)),
        argv=sys.argv, arch2_commit=git("rev-parse", "HEAD"), branch=git("branch", "--show-current"),
        git_dirty=bool(git("status", "--porcelain")), script_sha256=sha(Path(__file__)),
        spec_sha256=sha(HERE / "spec.json"), palette_sha256=sha(palette),
        inputs={r["path"]:r["sha256"] for r in sources["inputs"]},
        acquisition_record_sha256=sha(HERE/"sources.json"),
        attempt_log="attempts.json", attempt_log_sha256=sha(HERE/"attempts.json"),
        outputs={str(p.relative_to(output)):sha(p) for p in products},
        python=platform.python_version(), matplotlib=matplotlib.__version__, numpy=np.__version__,
        freetype=matplotlib.ft2font.__freetype_version__, pillow=pillow_version,
        platform=platform.platform(), machine=platform.machine(),
        deterministic="No stochastic operations. Matplotlib Agg and bundled DejaVu Sans; fixed svg.hashsalt and SOURCE_DATE_EPOCH=0.",
    )
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    for record in rows:
        if record["allowance_tokens"] == 1024:
            print(json.dumps(record))
    print(json.dumps(population))


if __name__ == "__main__":
    main()

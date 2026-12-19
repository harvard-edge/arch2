"""Rebuild the characterization lookups and figure offline from upstream records."""
from bisect import bisect_left
import csv
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager, ft2font
import numpy as np
from PIL import __version__ as pillow_version

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(REPO / "book"))
from _python.plots import COLORS, apply_style

CELL = "sky130_fd_sc_hd__buf_1"
LIB = "sky130_fd_sc_hd"
RAW = HERE / "raw"
SLEW_NS = 0.10
LOAD_PF = 0.010
EPOCH = "1609459200"
GROUP_LABELS = {"ff": "Fast–fast", "tt": "Typical", "ss": "Slow–slow"}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def read(path):
    return json.loads(path.read_bytes())


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def bracket(axis, target):
    need(all(x < y for x, y in zip(axis, axis[1:])), "non-increasing axis")
    need(axis[0] <= target <= axis[-1], "lookup outside grid")
    hi = max(1, bisect_left(axis, target))
    lo = hi - 1
    return lo, hi, (target-axis[lo]) / (axis[hi]-axis[lo])


def sample(corner, path, common):
    meta = read(RAW / "timing" / f"{LIB}__{corner}.lib.json")
    need(meta["default_operating_conditions"] == corner, "corner mismatch")
    operating = meta["operating_conditions,"+corner]
    # Per-view settings take precedence over shared library defaults.
    settings = common | meta
    need(settings["time_unit"] == "1ns", "unrecognized time unit")
    need(settings["comp_attribute,capacitive_load_unit"] == [1.0, "pf"], "load unit")
    cell = read(path)
    need(cell["cell_footprint"] == LIB+"__buf", "buffer footprint mismatch")
    need(cell["pin,A"]["direction"] == "input" and cell["pin,X"]["direction"] == "output", "pin mismatch")
    arc = cell["pin,X"]["timing"]
    need((arc["related_pin"], arc["timing_sense"], arc["timing_type"])
         == ("A", "positive_unate", "combinational"), "arc mismatch")
    [key] = [k for k in arc if k.startswith("cell_rise,")]
    template = settings["lu_table_template," + key.split(",", 1)[1]]
    need((template["variable_1"], template["variable_2"])
         == ("input_net_transition", "total_output_net_capacitance"), "axis mismatch")
    table = arc[key]
    x, y, z = table["index_1"], table["index_2"], table["values"]
    need(np.shape(z) == (len(x), len(y)), "table shape mismatch")
    i, j, t = bracket(x, SLEW_NS)
    k, m, u = bracket(y, LOAD_PF)
    low = (1-u)*z[i][k] + u*z[i][m]
    high = (1-u)*z[j][k] + u*z[j][m]
    return dict(temp_c=operating["temperature"], voltage_v=operating["voltage"],
                slew_low_ns=x[i], slew_high_ns=x[j], load_low_pf=y[k], load_high_pf=y[m],
                modeled_delay_ps=((1-t)*low+t*high)*1000)


def extract(source):
    tree = read(RAW / source["inventory"]["path"])
    need(tree["truncated"] is False, "incomplete inventory")
    inventory = {obj["path"]: obj for obj in tree["tree"]
                 if obj["path"].startswith(CELL+"__") and obj["path"].endswith(".lib.json")}
    common = read(RAW / "timing" / f"{LIB}__common.lib.json")
    rows, excluded = [], []
    for name, obj in sorted(inventory.items()):
        corner = name.removeprefix(CELL+"__").removesuffix(".lib.json")
        if corner.endswith("_ccsnoise"):
            excluded.append(name)
            continue
        path = RAW / "cells/buf" / name
        row = dict(corner=corner, process=corner.split("_")[0], input_slew_ns=SLEW_NS,
                   output_load_pf=LOAD_PF, source=path.relative_to(HERE).as_posix())
        try:
            data = path.read_bytes()
            oid = hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
            need(oid == obj["sha"], "inventory blob hash mismatch")
            row.update(sample(corner, path, common), status="ok")
        except (KeyError, ValueError, OSError, IndexError, TypeError) as error:
            row.update(status=f"missing: {error}")
        rows.append(row)
    need(sorted(excluded) == sorted(source["excluded_noise"]), "noise inventory mismatch")
    return rows, excluded


def draw(rows, folder):
    apply_style()
    mpl.rcParams.update({"svg.hashsalt": "sky130-buffer-corners", "font.family":"DejaVu Sans",
                         "svg.fonttype":"path","pdf.fonttype":42})
    rows = sorted(rows, key=lambda r: (list(GROUP_LABELS).index(r["process"]),
                                        r["temp_c"], r["voltage_v"]))
    fig, ax = plt.subplots(figsize=(6.55, 3.90))
    ax.set_axisbelow(True)
    ax.grid(False)
    ax.grid(axis="x", color=COLORS["grid"], linewidth=0.55)
    max_delay = max(r["modeled_delay_ps"] for r in rows)
    ax.set_xlim(0, max_delay*1.15)
    ax.set_ylim(len(rows)-0.3, -0.7)
    for i, r in enumerate(rows):
        delay = r["modeled_delay_ps"]
        if i and rows[i-1]["process"] != r["process"]:
            ax.axhline(i-0.5, color=COLORS["grid"], lw=0.75)
        ax.hlines(i, 0, delay, color=COLORS["evidence_tint"], lw=2)
        ax.plot(delay, i, "o", markersize=4.4, color=COLORS["evidence_ink"])
        ax.annotate(f"{delay:.1f}", (delay, i), xytext=(5, 0), textcoords="offset points",
                    ha="left", va="center", fontsize=7.5, color=COLORS["ink"],
                    bbox=dict(facecolor="white", edgecolor="none", pad=0.1))
    labels = []
    for i, r in enumerate(rows):
        p = r["process"]
        if not i or p != rows[i-1]["process"]:
            ax.text(-0.42, i, GROUP_LABELS[p], transform=ax.get_yaxis_transform(),
                    ha="left", va="center", fontsize=8.2, weight="bold", clip_on=False)
        label = f"{r['temp_c']:.0f} °C    {r['voltage_v']:.2f} V".replace("-", "−")
        labels.append(label)
    ax.set_yticks(range(len(rows)), labels, fontsize=7.9)
    ax.tick_params(axis="y", length=0, pad=7)
    ax.tick_params(axis="x", labelsize=8)
    ax.set_xlabel("Modeled rising propagation delay (ps)", fontsize=9, labelpad=7)
    fig.subplots_adjust(left=0.28, right=0.98, top=0.98, bottom=0.14)
    for ext in ["svg", "pdf", "png"]:
        fig.savefig(folder / ("buffer-corners."+ext), dpi=300, bbox_inches="tight",
                    pad_inches=0.06)
    plt.close(fig)


def main():
    started = datetime.now(timezone.utc).isoformat()
    os.environ["SOURCE_DATE_EPOCH"] = EPOCH
    source = read(HERE/"source.json")
    paths = [RAW/i["path"] for i in [source["inventory"], *source["inputs"]]]
    for path, item in zip(paths, [source["inventory"], *source["inputs"]]):
        need(digest(path) == item["sha256"], "input digest mismatch: "+str(path))
    rows, excluded = extract(source)
    derived, fig = HERE / "derived", HERE / "figure"
    for folder in [derived, fig]:
        folder.mkdir(exist_ok=True)
    fields = ["corner", "process", "temp_c", "voltage_v", "input_slew_ns", "output_load_pf",
              "slew_low_ns", "slew_high_ns", "load_low_pf", "load_high_pf",
              "modeled_delay_ps", "status", "source"]
    with (derived/"buffer-corners.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    valid = [r for r in rows if r["status"] == "ok"]
    need(len(valid) >= 2, "fewer than two comparable views")
    low = min(valid, key=lambda r: r["modeled_delay_ps"])
    high = max(valid, key=lambda r: r["modeled_delay_ps"])
    summary = dict(eligible=len(rows), used=len(valid), missing=len(rows)-len(valid),
                   excluded_noise=excluded, min_ps=low["modeled_delay_ps"], min_corner=low["corner"],
                   max_ps=high["modeled_delay_ps"], max_corner=high["corner"],
                   max_min_ratio=high["modeled_delay_ps"]/low["modeled_delay_ps"])
    dump(derived/"summary.json", summary)
    draw(valid, fig)
    outputs = {p.relative_to(HERE).as_posix():digest(p) for folder in (derived,fig)
               for p in sorted(folder.iterdir()) if p.is_file()}
    inputs = {str(p.relative_to(HERE)):digest(p) for p in paths}
    for name in ["spec.json","source.json","collect.py","build.py","attempts.md"]:
        inputs[name] = digest(HERE/name)
    inputs.update({str(p.relative_to(REPO)):digest(p) for p in
                   [REPO/"book/_python/plots.py",REPO/"book/_styles/arch2.mplstyle"]})
    font = Path(font_manager.findfont("DejaVu Sans"))
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=HERE, text=True).strip()
    manifest = dict(started_utc=started, finished_utc=datetime.now(timezone.utc).isoformat(),
                    package_root=str(HERE.relative_to(REPO)), base_commit=git("rev-parse","HEAD"),
                    working_tree_dirty=bool(git("status","--porcelain")), source_rev=source["revision"],
                    collection="python3 collect.py", command="python3 build.py", producer_command="python3 build.py --record",
                    source_epoch=EPOCH, deterministic="fixed layout, no random sampling", 
                    python=sys.version, platform=platform.platform(), architecture=platform.machine(),
                    matplotlib=mpl.__version__, numpy=np.__version__, freetype=ft2font.__freetype_version__,
                    pillow=pillow_version, font=font.name, font_sha256=digest(font),
                    inputs_sha256=inputs, outputs_sha256=outputs)
    record = HERE/"manifest.json"
    if sys.argv[1:] == ["--record"]:
        dump(record, manifest)
    else:
        old = read(record)
        need(old["inputs_sha256"] == inputs and old["outputs_sha256"] == outputs, "artifact hashes differ from manifest")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

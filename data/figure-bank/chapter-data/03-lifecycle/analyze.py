"""Count recorded OpenTitan design and verification milestones by IP revision."""
import csv
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys

import hjson
os.environ["SOURCE_DATE_EPOCH"] = "0"
os.environ["MPLBACKEND"] = "Agg"
import matplotlib as mpl
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "book"))
from _python.plots import apply_style, COLORS, save_figure_bundle

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def save_csv(path, rows, fields):
    with path.open("w", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

def utc():
    return datetime.now(timezone.utc).isoformat()

started = utc()
collection = json.loads((HERE / "collection.json").read_text())
rows = []
no_versions = []
inputs = []
for receipt in collection["files"]:
    path = HERE / "raw/opentitan" / receipt["path"]
    if receipt["path"] == "doc/project_governance/development_stages.md":
        continue  # Context link only; its contents do not set any observed value.
    if sha(path) != receipt["sha256"]:
        raise ValueError(f"Receipt mismatch: {path}")
    inputs.append(path)
    if path.suffix != ".hjson":
        continue
    source = hjson.loads(path.read_text())
    ip = path.parent.parent.name
    fmt = "standalone" if path.name.endswith(".prj.hjson") else "embedded"
    revisions = source.get("revisions", [source] if source.get("version") else [])
    if not revisions:
        no_versions.append(receipt["path"])
    for revision in revisions:
        ds = revision.get("design_stage", "")
        vs = revision.get("verification_stage", "")
        version = revision.get("version", "")
        reason = ""
        if source.get("name") != ip or revision.get("name", ip) != ip:
            reason = "conflicting IP identity"
        elif not version:
            reason = "missing version"
        elif ds not in {"D0","D1","D2","D2S","D3"} or vs not in {"V0","V1","V2","V2S","V3"}:
            reason = "missing or undocumented stage"
        rows.append(dict(ip=ip, version=version, design_stage=ds, verification_stage=vs,
                         format=fmt, source=receipt["path"], reason=reason))
grouped = defaultdict(list)
for row in rows:
    grouped[(row["ip"], row["version"])].append(row)
for copies in grouped.values():
    if len(copies) > 1:
        if len({(r["design_stage"], r["verification_stage"], r["reason"]) for r in copies}) > 1:
            for row in copies:
                row["reason"] = "conflicting duplicate"
        else:
            for row in copies[1:]:
                row["reason"] = "duplicate copy"
valid = [r for r in rows if not r["reason"]]
if not valid:
    raise ValueError("No usable stage pairs")
def count(data):
    return Counter((r["design_stage"] == "D3", r["verification_stage"] == "V3") for r in data)
table = []
for fmt in ["all", "standalone", "embedded"]:
    counts = count([r for r in valid if fmt == "all" or r["format"] == fmt])
    for ds in (True,False):
        for vs in (True,False):
            table.append(dict(source_format=fmt,design="D3" if ds else "Before D3",
                              verification="V3" if vs else "Before V3",ip_versions=counts[ds,vs]))
derived = HERE / "derived"
derived.mkdir(exist_ok=True)
save_csv(derived / "revisions.csv",rows,list(rows[0]))
save_csv(derived / "counts.csv",table,list(table[0]))
summary=dict(ip_files=len({r["source"] for r in rows}|set(no_versions)),files_without_versions=no_versions,
             revisions=len(rows),paired=len(valid),unresolved=[r for r in rows if r["reason"]],
             d3=sum(r["design_stage"]=="D3" for r in valid),counts=table[:4],
             unmatched_ip_directories=collection["unmatched_ip_dirs"])
(derived / "summary.json").write_text(json.dumps(summary,indent=2)+"\n")

apply_style()
mpl.rcParams["svg.hashsalt"]="opentitan-ip-stage-pairs-v1"
fig,ax=plt.subplots(figsize=(4.9,1.82))
ax.set_xlim(0,2)
ax.set_ylim(0,2)
for row in table[:4]:
    x=int(row["verification"]=="V3")
    y=int(row["design"]=="D3")
    color="decision" if x and y else ("constraints" if y else "workload")
    ax.add_patch(plt.Rectangle((x+.015,y+.025),.97,.95,
                  facecolor=COLORS[color+"_tint"] if row["ip_versions"] else COLORS["row"],
                  edgecolor=COLORS["grid"],linewidth=.6))
    ax.text(x+.5,y+.5,str(row["ip_versions"]),ha="center",va="center",
            color=COLORS["ink"],fontsize=13,fontweight="bold")
ax.set_xticks([.5,1.5],["Before V3","V3 complete"])
ax.set_yticks([.5,1.5],["Before D3","D3 complete"])
ax.set_xlabel("Recorded verification stage")
ax.set_ylabel("Recorded design stage")
ax.set_title("OpenTitan IP revisions with both stages recorded",pad=6)
ax.tick_params(length=0)
ax.grid(False)
for spine in ax.spines.values():
    spine.set_visible(False)
files=save_figure_bundle(fig,HERE/"figure"/"ip-review-stages")
plt.close(fig)
outputs=list(derived.glob("*"))+list(files.values())
extra=[HERE/k for k in ["collect.py","analyze.py","collection.json","ip-review-spec.md",
       "ip-source-amendment.md","spec.md","archive-spec.md","attempts.json"]]
def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()
def hashes(paths):
    return {os.path.relpath(p,HERE):sha(p) for p in sorted(paths)}
manifest=dict(evidence_class="Measured counts of declarations in primary hardware design records; unaudited.",
    command="uv run --no-project --with hjson==3.1.0 --with matplotlib==3.10.8 python analyze.py",
    started_utc=started,finished_utc=utc(),base_commit=git("rev-parse","HEAD"),
    source_revision=collection["revision"],source_access_log="collection.json",
    code_sha256=sha(HERE/"analyze.py"),spec_hashes=hashes([HERE/"ip-review-spec.md",HERE/"ip-source-amendment.md"]),
    git_dirty=bool(git("status","--porcelain")),git_status=git("status","--short","--",str(HERE)),
    inputs=hashes(inputs+extra+[ROOT/"book/_python/plots.py",ROOT/"book/_styles/arch2.mplstyle"]),
    outputs=hashes(outputs),determinism="No RNG; SOURCE_DATE_EPOCH=0 and constant svg.hashsalt.",
    os=platform.platform(),machine=platform.machine(),python=sys.version,hjson=hjson.__version__,
    matplotlib=mpl.__version__,attempts="attempts.json")
(HERE/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
print(json.dumps(summary,indent=2))

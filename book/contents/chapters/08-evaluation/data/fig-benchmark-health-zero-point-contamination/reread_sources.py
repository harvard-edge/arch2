#!/usr/bin/env python3
"""Read every plotted value again from the retained papers and compare it with the two CSV files.

The original transcription of 2026-09-28 did not record which arXiv versions were read. This script
fixes the source from now on: it opens the retained PDFs, checks their hashes, reads the values with
pdftotext, and stops if any value in the CSV files differs. It writes source-readings.json.

Usage: python3 reread_sources.py [FOLDER_WITH_PDFS]
"""
import csv
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PDFS = Path(sys.argv[1]) if len(sys.argv) > 1 else (
    Path.home() / "Documents/Arch2-Private-Sources/figure-sources" / HERE.name)
SOURCES = {
    "WangEtAl2025VeriContaminated.pdf": "276853ff0390ea92c6aaf6f769b1c4e3b288232c23e20ef712d24d5920a6e142",
    "ZhuEtAl2025AgenticBenchmarks.pdf": "6bee07172c55c1146fdc8a14e0a4839854f7b4be36616729fda3ee6d519a698b",
}


def text(name, *options):
    path = PDFS / name
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != SOURCES[name]:
        raise SystemExit(f"{name}: hash {digest} is not the retained copy")
    return subprocess.run(["pdftotext", *options, str(path), "-"], capture_output=True, text=True, check=True).stdout


def rows(name):
    with (HERE / name).open(encoding="utf-8") as handle:
        return list(csv.DictReader(line for line in handle if not line.startswith("#")))


table = text("WangEtAl2025VeriContaminated.pdf", "-layout")
version = re.search(r"arXiv:2503\.13572v\d+", table)[0]
readings, wrong = {"table_source": version, "table": {}, "prose": {}}, []
for row in rows("chapter10-verilog-contamination.csv"):
    # Columns: CDD on RTLLM and VerilogEval, Min-K% on both, then pass@1 on both.
    line = re.search(r"^ *" + re.escape(row["model"]) + r" +((?:\d+\.\d+ +){5}\d+\.\d+)", table, re.M)
    values = [float(v) for v in line[1].split()]
    offset = {"RTLLM": 0, "VerilogEval": 1}[row["benchmark"]]
    got = values[offset], values[4 + offset]
    readings["table"][f"{row['model']} / {row['benchmark']}"] = got
    if got != (float(row["cdd_pct"]), float(row["pass1_pct"])):
        wrong.append((row["model"], row["benchmark"], got))

prose = re.sub(r"\s+", " ", text("ZhuEtAl2025AgenticBenchmarks.pdf"))
PATTERNS = {
    "SWE-Lancer": (r"(\d+)% on SWE-Lancer \[48\] without resolving any tasks", 1),
    "tau-bench (airline)": (r"trivial agent to pass (\d+)% of tasks without knowledge of airline", 1),
    "KernelBench": (r"overestimates agents. capabilities in generating correct kernel functions by (\d+)% in absolute terms", 1),
    "OSWorld (Chrome)": (r"agent for OSWorld, by (\d+)% in absolute terms", -1),
}
for row in rows("chapter10-agentic-benchmark-flaws.csv"):
    pattern, sign = PATTERNS[row["benchmark"]]
    match = re.search(pattern, prose)
    if not match:
        wrong.append((row["benchmark"], "passage not found"))
        continue
    got = sign * int(match[1])
    readings["prose"][row["benchmark"]] = {"value_pct": got, "passage": match[0]}
    if got != float(row["value_pct"]):
        wrong.append((row["benchmark"], got))

readings["sources"] = SOURCES
(HERE / "source-readings.json").write_text(json.dumps(readings, indent=2) + "\n", encoding="utf-8")
print(f"{len(readings['table'])} table rows and {len(readings['prose'])} passages read; {len(wrong)} differ")
if wrong:
    raise SystemExit(str(wrong))

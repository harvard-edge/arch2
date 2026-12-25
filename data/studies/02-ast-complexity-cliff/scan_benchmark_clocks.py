#!/usr/bin/env python3
"""List the edge-triggered signals and the bus-like ports in each benchmark reference file.

    python3 scan_benchmark_clocks.py CHECKOUTS

CHECKOUTS holds the pinned verilog-eval and RTLLM checkouts. The script checks every file
against the hash in hardware_ast_complexity_measured.csv and writes
benchmark_clock_scan.csv. The scan only finds candidates. The files it lists were then read
by hand, and a note in REPRODUCE.md records that reading.
"""
import csv
import hashlib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUS = re.compile(r"\b\w*(awvalid|arvalid|wvalid|rvalid|bvalid|tvalid|tready|awaddr|araddr|haddr|htrans|hready|"
                 r"psel|penable|pready|paddr|wb_\w+|cyc_[io]|stb_[io]|ack_[io]|scl|sda|sclk|mosi|miso)\w*\b", re.I)


def main() -> None:
    root = Path(sys.argv[1])
    rows, seen = [], set()
    for r in csv.DictReader(l for l in (HERE / "hardware_ast_complexity_measured.csv").open() if l[0] != "#"):
        key = (r["dataset_name"], r["source_path"])
        if r["dataset_name"] not in ("VerilogEval", "RTLLM") or key in seen:
            continue  # one row per module there, one per file here
        seen.add(key)
        path = next(root.glob(f"*/{r['source_path']}"))
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != r["source_sha256"]:
            raise SystemExit(f"hash mismatch: {path}")
        text = re.sub(r"//.*|/\*.*?\*/", "", data.decode("utf-8", "replace"), flags=re.M)
        edges = sorted(set(re.findall(r"\b(?:posedge|negedge)\s+(\w+)", text)))
        rows.append({"dataset": r["dataset_name"], "source_path": r["source_path"], "source_sha256": r["source_sha256"],
                     "edge_signals": " ".join(edges), "edge_signal_count": len(edges),
                     "bus_like_names": " ".join(sorted({m.group(0) for m in BUS.finditer(text)}))})
    with (HERE / "benchmark_clock_scan.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    for name in ("VerilogEval", "RTLLM"):
        mine = [r for r in rows if r["dataset"] == name]
        print(name, len(mine), "files,", sum(r["edge_signal_count"] > 1 for r in mine), "with more than one edge signal,",
              sum(bool(r["bus_like_names"]) for r in mine), "with a bus-like name")


if __name__ == "__main__":
    main()

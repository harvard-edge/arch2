"""Recover receive and transmit capacities from pinned Earl Grey RTL, offline by default."""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
FIFO = re.compile(r"prim_fifo_sync\s*#\(([^;]+?)\)\s*u_uart_(tx|rx)fifo\s*\(")
CONSTANT = re.compile(r"(?:localparam|parameter)\s+int\s+(\w+)\s*=\s*(\d+)\s*;")


def read_source(source, raw_base_url, revision, fetch):
    path = HERE / source["file"]
    if fetch:
        url = f'{raw_base_url}/{revision}/{source["upstream_path"]}'
        original = subprocess.check_output(["curl", "--fail", "--silent", "--show-error",
                                            "--location", "--max-time", "30", url])
    else:
        original = gzip.decompress(path.read_bytes())
    if hashlib.sha256(original).hexdigest() != source["sha256"]:
        raise ValueError(f"Unexpected source checksum for {path.name} at {revision}")
    if fetch:
        path.write_bytes(gzip.compress(original, mtime=0))
    return original.decode("utf-8")


def fifo_bindings(core, package):
    bindings = {}
    for parameters, direction in FIFO.findall(core):
        depth = re.search(r"\.Depth\s*\(\s*(\w+)\s*\)", parameters).group(1)
        width = int(re.search(r"\.Width\s*\(\s*(\d+)\s*\)", parameters).group(1))
        constants = [int(value) for name, value in CONSTANT.findall(core + "\n" + package) if name == depth]
        if width != 8 or len(constants) != 1 or direction in bindings:
            raise ValueError(f"Ambiguous FIFO binding for {direction}")
        bindings[direction] = (depth, constants[0])
    if set(bindings) != {"rx", "tx"}:
        raise ValueError("Could not identify both FIFO instances")
    return bindings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="replace cached sources from the pinned URLs after checking their hashes")
    args = parser.parse_args()
    manifest = json.loads((HERE / "source_manifest.json").read_text())
    rows = []
    for state in manifest["states"]:
        files = {name: read_source(src, manifest["raw_base_url"], state["revision"], args.fetch)
                 for name, src in state["sources"].items()}
        bindings = fifo_bindings(files["uart_core.sv"], files["uart_reg_pkg.sv"])
        top = files["top_earlgrey.sv"]
        instances = re.findall(r"\buart\s*#\(([^;]+?)\)\s*(u_uart\d+)\s*\(", top)
        if not instances or any("depth" in params.lower() for params, _ in instances):
            raise ValueError("Check top-level depth overrides before using the UART defaults")
        rx_name, rx_bytes = bindings["rx"]
        tx_name, tx_bytes = bindings["tx"]
        rows.append((state["id"], state["revision"], rx_name, tx_name, rx_bytes, tx_bytes,
                     rx_bytes + tx_bytes, len(instances)))
    path = HERE / "derived/depths.csv"
    path.parent.mkdir(exist_ok=True)
    with path.open("w", newline="") as out:
        csv_out = csv.writer(out, lineterminator="\n")
        csv_out.writerow(("stage", "revision", "rx_depth_expression", "tx_depth_expression",
                          "rx_bytes", "tx_bytes", "payload_bytes_per_uart", "uart_instances"))
        csv_out.writerows(rows)
    print(f"Recovered {len(rows)} revision records in {path.relative_to(HERE)}")


if __name__ == "__main__":
    main()

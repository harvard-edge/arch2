"""Rebuild the exact-coordinate comparison and its stop decision from raw Liberty tables."""
import csv
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys

HERE = Path(__file__).resolve().parent
LIB = "sky130_fd_sc_hd"
REV = "ac7fb61f06e6470b94e8afdf7c25268f62fbd7b1"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text(), parse_float=Decimal, parse_int=Decimal)


def number(value):
    return format(value.normalize(), "f")


def output_csv(path, header, rows):
    with path.open("w", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def main():
    dest = HERE / "derived"
    dest.mkdir(exist_ok=True)
    spec = json.loads((HERE / "spec.json").read_text())
    sources = json.loads((HERE / "sources.json").read_text())
    assert sources["revision"] == REV
    inputs = {}
    for item in sources["files"]:
        path = HERE / item["path"]
        assert sha(path) == item["sha256"], path
        inputs[item["path"]] = item["sha256"]
    for name in ["spec.json", "attempts.json", "sources.json"]:
        inputs[name] = sha(HERE / name)

    common = load(HERE / "raw" / "timing" / f"{LIB}__common.lib.json")
    assert common["time_unit"] == "1ns"
    assert common["comp_attribute,capacitive_load_unit"] == [1, "pf"]
    template = "del_1_7_7"
    axes = common[f"lu_table_template,{template}"]
    assert (axes["variable_1"], axes["variable_2"]) == ("input_net_transition", "total_output_net_capacitance")
    tables = {}
    for corner in spec["corners"]:
        matches = list((HERE / "raw/cells/inv").glob(f"{LIB}__inv_1__{corner}*.lib.json"))
        assert len(matches) == 1, corner
        cell = load(matches[0])
        env = load(HERE / "raw/timing" / matches[0].name.replace("__inv_1__", "__"))
        assert f"operating_conditions,{corner}" in env
        arc = cell["pin,Y"]["timing"]
        assert cell["pin,Y"]["function"] == "(!A)"
        assert arc["related_pin"] == "A" and arc["timing_type"] == "combinational"
        assert arc["timing_sense"] == "negative_unate" and "when" not in arc
        grid = arc[f"cell_rise,{template}"]
        assert all(sorted(set(grid[k])) == grid[k] for k in ("index_1","index_2"))
        assert len(grid["values"]) == len(grid["index_1"])
        assert all(len(r) == len(grid["index_2"]) for r in grid["values"])
        tables[corner] = grid

    common_slews = sorted(set.intersection(*(set(t["index_1"]) for t in tables.values())))
    common_loads = sorted(set.intersection(*(set(t["index_2"]) for t in tables.values())))
    scale = Decimal(1000)
    coords = []
    matched = []
    for corner, grid in tables.items():
        for axis, quantity, shared in (("index_1", "input_slew_ps", common_slews), ("index_2", "output_load_fF", common_loads)):
            for coordinate in grid[axis]:
                coords.append([corner, quantity, number(coordinate * scale), coordinate in shared])
        for slew in common_slews:
            for load_val in common_loads:
                delay = grid["values"][grid["index_1"].index(slew)][grid["index_2"].index(load_val)]
                matched.append([corner, number(slew * scale), number(load_val * scale), number(delay * scale)])
    output_csv(dest/"coordinates.csv", ["corner","quantity","value","shared_by_all"], coords)
    output_csv(dest/"matched_points.csv", ["corner","input_slew_ps","output_load_fF","cell_rise_delay_ps"], matched)
    if common_loads and common_slews:
        reference_load = number(common_loads[(len(common_loads)-1)//2] * scale)
        reference_slew = number(common_slews[(len(common_slews)-1)//2] * scale)
        at_reference = {corner: Decimal(d) for corner,slew,load_val,d in matched if slew == reference_slew and load_val == reference_load}
        ratio = number(at_reference["ss_100C_1v60"] / at_reference["ff_n40C_1v95"])
    else:
        ratio = None
    result = {
        "evidence_class": "derived from published library timing-model tables",
        "corners": {k:{"source_slews":len(t["index_1"]), "source_loads":len(t["index_2"]), "table_entries":len(t["index_1"])*len(t["index_2"])} for k,t in tables.items()},
        "common_slews_ps":[number(v*scale) for v in common_slews],
        "common_loads_fF":[number(v*scale) for v in common_loads],
        "matched_slow_over_fast_delay_at_reference":ratio,
        "sufficient_for_plot":bool(common_slews) and len(common_loads) >= 3,
    }
    (dest/"decision.json").write_text(json.dumps(result,indent=2)+"\n")
    status = subprocess.check_output(["git", "status", "--porcelain"], cwd=HERE, text=True)
    manifest = {
        "command":"python3 data/figure-bank/chapter-data/04-representations/check_grids.py",
        "ran_utc":datetime.now(timezone.utc).isoformat(),
        "git_head":subprocess.check_output(["git","rev-parse","HEAD"],cwd=HERE,text=True).strip(),
        "git_dirty":bool(status.strip()),"git_status":status.splitlines(),
        "source_script_sha256":sha(Path(__file__)), "inputs_sha256":inputs,
        "outputs_sha256":{p.name:sha(p) for p in sorted(dest.iterdir())},
        "environment":{"python":sys.version,"platform":platform.platform(),"machine":platform.machine(),"packages":"standard library"},
        "determinism":"Exact decimal axes, sorted intersection and frozen lower-middle rule; no sampling or seed.",
    }
    (HERE/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print(json.dumps(result,indent=2))


if __name__ == "__main__":
    main()

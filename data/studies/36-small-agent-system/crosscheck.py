"""Simulate each tested netlist again with a second tool, Icarus Verilog, and compare."""
import json, re, subprocess, sys, tempfile
from pathlib import Path

folder, old_test = Path(sys.argv[1]), Path(sys.argv[2]).resolve()
agree = total = 0
for line in (folder / "records.jsonl").read_text().splitlines():
    r = json.loads(line)
    if r["cases"] is None or not r["status"].startswith("complete"):
        continue
    netlist = (folder / "attempts" / r["attempt"] / "netlist.json").resolve()
    with tempfile.TemporaryDirectory() as work:
        go = lambda *c: subprocess.run(c, cwd=work, check=True, capture_output=True, text=True).stdout
        go("yosys", "-p", f"read_json {netlist}; write_verilog -noattr gates.v")
        go("iverilog", "-o", "sim", str(old_test), "gates.v")
        cases, wrong = map(int, re.search(r"cases=(\d+) wrong=(\d+)", go("vvp", "-n", "sim")).groups())
    total += 1
    agree += (cases, wrong) == (r["cases"], r["wrong"])
    print(r["attempt"], "harness", r["cases"], r["wrong"], "| Icarus", cases, wrong)
print("agree:", agree, "of", total)

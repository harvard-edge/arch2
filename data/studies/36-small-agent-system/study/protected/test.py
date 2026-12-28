"""Test and count one netlist of NAND gates and inverters."""
import json, sys

PORTS = {"a": ("input", 8), "b": ("input", 8), "p": ("output", 16)}
PINS = {"$_NAND_": {"A", "B", "Y"}, "$_NOT_": {"A", "Y"}}
CASES = 65536                              # case n has a = n // 256, b = n % 256
ALL = (1 << CASES) - 1

def column(bit):
    """Pack one signal's value in every case into one integer, case 0 lowest."""
    return int("".join("1" if bit(n) else "0" for n in reversed(range(CASES))), 2)

def examine(module):
    ports, cells = module["ports"], list(module["cells"].values())
    if {k: (v["direction"], len(v["bits"])) for k, v in ports.items()} != PORTS or \
            any("upto" in v or "offset" in v for v in ports.values()):
        return {"rejected": "the ports differ from the brief"}
    for c in cells:
        pins = c["connections"]
        if set(pins) != PINS.get(c["type"]) or any(len(w) != 1 for w in pins.values()) \
                or not isinstance(pins["Y"][0], int):
            return {"rejected": "a cell is neither a NAND gate nor an inverter"}
    value = {"0": 0, "1": ALL}
    for i in range(8):
        value[ports["a"]["bits"][i]] = column(lambda n: n >> (8 + i) & 1)
        value[ports["b"]["bits"][i]] = column(lambda n: n >> i & 1)
    if len(value) != 18:                   # two constants and sixteen input wires
        return {"rejected": "an input is tied or driven inside the design"}
    waiting = [{pin: w[0] for pin, w in c["connections"].items()} for c in cells]
    if len(value) + len(waiting) != len(set(value) | {c["Y"] for c in waiting}):
        return {"rejected": "a wire has two drivers"}
    while waiting:
        ready = [c for c in waiting if c["A"] in value and c.get("B", "1") in value]
        if not ready:
            return {"rejected": "a gate has no settled input"}
        for c in ready:
            value[c["Y"]] = ALL ^ (value[c["A"]] & value[c.get("B", "1")])
        waiting = [c for c in waiting if c["Y"] not in value]
    if any(w not in value for w in ports["p"]["bits"]):
        return {"rejected": "an output has no settled value"}
    wrong = 0
    for i, w in enumerate(ports["p"]["bits"]):
        wrong |= value[w] ^ column(lambda n: (n // 256) * (n % 256) >> i & 1)
    return {"cases": CASES, "wrong": wrong.bit_count(), "cells": len(cells)}

with open(sys.argv[1]) as netlist:
    print(json.dumps(examine(json.load(netlist)["modules"]["mult8"])))

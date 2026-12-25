#!/usr/bin/env python3
"""Check the five raw runs beyond what analyze.py checks. Stops at the first run that fails.

    check_runs.py [--folder F]    F holds raw/, runs.jsonl, and the study's scripts (default: this folder)

An audit found that analyze.py would accept some impossible inputs. This script was written after
the runs, and analyze.py was left as it was committed. It changes no result.
"""
import argparse
import csv
import datetime as dt
import hashlib
import json
import math
import random
from pathlib import Path

SIZES = [16, 24, 32, 48, 64, 96, 128, 192, 256, 384, 512, 768, 1024, 1536, 2048, 3072]
ARMS = ["cpu_single", "mps_resident", "mps_copy", "cpu_bmm", "mps_16_launch", "mps_bmm"]  # order in collect.py
PANEL = dict(zip(ARMS, "aaabbb"))
COLUMNS = ["run_id", "n", "panel", "arm", "arm_order", "rep", "seconds"]
REPS = 31


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def expected_rows(run):
    """Every row's identity, in the order collect.py must write it for this run's seed."""
    rng, rows = random.Random(3500 + run), []
    for n in SIZES:
        order = list(ARMS)
        rng.shuffle(order)
        for position, arm in enumerate(order):
            rows += [(str(run), str(n), PANEL[arm], arm, str(position), str(rep)) for rep in range(REPS)]
    return rows


def check(folder):
    log = [json.loads(line) for line in (folder / "runs.jsonl").read_text().splitlines()]
    previous_end = None
    for run in range(1, 6):
        table, record = folder / f"raw/run-{run}.csv", folder / f"raw/run-{run}.host.json"
        host = json.loads(record.read_text())
        with table.open() as handle:
            reader = csv.DictReader(handle)
            rows = list(reader)
        want = expected_rows(run)
        seconds = [float(row["seconds"]) for row in rows]
        start, end = (dt.datetime.fromisoformat(host[k]) for k in ("timestamp_start", "timestamp_end"))
        use = [(u["n"], u["arm"]) for u in host["host_cpu_use"]]
        entries = [e for e in log if e["type"] == "run" and e.get("reason") == f"planned run {run}" and e["exit_code"] == 0]
        entry = entries[0] if len(entries) == 1 else {}
        logged = dt.datetime.strptime(entry.get("run_id", "19700101T000000Z"), "%Y%m%dT%H%M%S%z")
        outputs = {Path(k).name: v for k, v in entry.get("changed_outputs", {}).items()}
        tests = {
            "columns are the planned ones": reader.fieldnames == COLUMNS,
            "rows, sizes, arms, and seeded order are the planned ones": [tuple(r[c] for c in COLUMNS[:-1]) for r in rows] == want,
            "every time is finite and above zero": all(math.isfinite(s) and s > 0 for s in seconds),
            "timed calls fit inside the run": sum(seconds) < host["elapsed_seconds"],
            "the run ends after it starts": start < end,
            "clock times agree with the elapsed time": abs((end - start).total_seconds() - host["elapsed_seconds"]) < 3,
            "the run starts after the one before it ends": previous_end is None or start >= previous_end,
            "command and run number agree": host["command"] == f"collect.py --run-id {run}" and host["run_id"] == run,
            "seed is the planned one": host["seed"] == 3500 + run,
            "processor use was recorded in execution order": use == list(dict.fromkeys((int(w[1]), w[3]) for w in want)),
            "processor use is finite and not negative": all(math.isfinite(u["cpu_seconds_per_wall_second"]) and u["cpu_seconds_per_wall_second"] >= 0 for u in host["host_cpu_use"]),
            "loads are finite": all(math.isfinite(x) for k in ("load_average_start", "load_average_end") for x in host[k]),
            "exactly one logged run finished": len(entries) == 1,
            "the log and the host record name the same start": abs((start - logged).total_seconds()) < 5,
            "raw files match the hashes logged when they were written": outputs == {table.name: sha(table), record.name: sha(record)},
            "scripts match the hashes logged at the run": all(entry.get("code_hashes", {}).get(f) == sha(folder / f) for f in ("collect.py", "analyze.py", "plot.py")),
        }
        failed = [name for name, met in tests.items() if not met]
        if failed:
            raise SystemExit(f"run {run} failed: {failed}")
        print(f"run {run}: {len(tests)} checks passed, {len(rows)} rows")
        previous_end = end


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--folder", type=Path, default=Path(__file__).resolve().parent)
    check(parser.parse_args().folder)

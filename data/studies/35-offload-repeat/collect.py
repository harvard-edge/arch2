#!/usr/bin/env python3
"""Time matrix products on the host CPU and the Apple GPU. See PLAN.md.

    collect.py --run-id K    one run in a fresh process; writes raw/run-K.csv and raw/run-K.host.json
    collect.py --smoke       two sizes, three repetitions; writes nothing and prints no comparison

One n x n product:
  cpu_single      torch.matmul on the host
  mps_resident    torch.matmul on operands already on the GPU, then a wait
  mps_copy        both operands copied to the GPU, torch.matmul, result copied back, then a wait
Sixteen n x n products:
  cpu_bmm         one torch.bmm on the host
  mps_16_launch   sixteen torch.matmul calls on the GPU, with a wait after each
  mps_bmm         one torch.bmm on the GPU, then a wait

The timed region holds the whole call: dispatch, output allocation, and the wait.
"""
import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import platform
import random
import re
import subprocess
import sys
import time
from pathlib import Path

import torch

HERE = Path(__file__).resolve().parent
MAX_LOAD = 6.0
SIZES = [16, 24, 32, 48, 64, 96, 128, 192, 256, 384, 512, 768, 1024, 1536, 2048, 3072]
BATCH = 16
ARMS = {
    "a": ["cpu_single", "mps_resident", "mps_copy"],
    "b": ["cpu_bmm", "mps_16_launch", "mps_bmm"],
}


def sh(cmd):
    try:
        return subprocess.run(
            cmd, capture_output=True, text=True, timeout=20
        ).stdout.strip()
    except Exception as exc:  # noqa: BLE001
        return f"unavailable: {exc}"


def host_state(args):
    cfg = torch.__config__.show()
    blas = re.search(r"BLAS_INFO=(\w+)", cfg)
    return {
        "run_id": args.run_id,
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "plan_sha256": hashlib.sha256((HERE / "PLAN.md").read_bytes()).hexdigest(),
        "git_commit": sh(["git", "-C", str(HERE), "rev-parse", "HEAD"]),
        "study_folder_changes": sh(["git", "-C", str(HERE), "status", "--porcelain", "--", "PLAN.md", "collect.py", "analyze.py", "plot.py"]),
        "wait_after_each_of_sixteen_calls": True,
        "load_average_start": os.getloadavg(),
        "timestamp_start": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "cpu_model": sh(["sysctl", "-n", "machdep.cpu.brand_string"]),
        "cpu_logical": sh(["sysctl", "-n", "hw.ncpu"]),
        "cpu_perflevel0_cores": sh(["sysctl", "-n", "hw.perflevel0.physicalcpu"]),
        "cpu_perflevel1_cores": sh(["sysctl", "-n", "hw.perflevel1.physicalcpu"]),
        "memory_bytes": sh(["sysctl", "-n", "hw.memsize"]),
        "os": f"{platform.system()} {platform.mac_ver()[0]} (Darwin {platform.release()})",
        "python": sys.version.split()[0],
        "torch_version": torch.__version__,
        "torch_num_threads": torch.get_num_threads(),
        "torch_blas_info": blas.group(1) if blas else "unknown",
        "torch_config_show": cfg,
        "torch_parallel_info": torch.__config__.parallel_info(),
        "mps_available": torch.backends.mps.is_available(),
        "power_source": sh(["pmset", "-g", "batt"]),
        "thermal": sh(["pmset", "-g", "therm"]),
        "sizes": args.sizes,
        "batch": BATCH,
        "reps": args.reps,
        "warmup": args.warmup,
        "seed": args.seed,
        "command": " ".join(sys.argv),
    }


def timed(fn, reps, warmup):
    for _ in range(warmup):
        fn()
    out = []
    for _ in range(reps):
        t0 = time.perf_counter()
        fn()
        out.append(time.perf_counter() - t0)
    return out


def make_arms(n, dev):
    a, b = (torch.randn(n, n, dtype=torch.float32) for _ in range(2))
    a16, b16 = (torch.randn(BATCH, n, n, dtype=torch.float32) for _ in range(2))
    ad, bd = a.to(dev), b.to(dev)
    a16d, b16d = a16.to(dev), b16.to(dev)
    assert {x.dtype for x in (ad, bd, a16d, b16d)} == {torch.float32} and ad.device.type == "mps"
    torch.mps.synchronize()

    def cpu_single():
        return torch.matmul(a, b)

    def mps_resident():
        c = torch.matmul(ad, bd)
        torch.mps.synchronize()
        return c

    def mps_copy():
        c = torch.matmul(a.to(dev), b.to(dev)).cpu()
        torch.mps.synchronize()
        return c

    def cpu_bmm():
        return torch.bmm(a16, b16)

    def mps_16_launch():
        cs = []
        for i in range(BATCH):
            cs.append(torch.matmul(a16d[i], b16d[i]))
            torch.mps.synchronize()
        return cs

    def mps_bmm():
        c = torch.bmm(a16d, b16d)
        torch.mps.synchronize()
        return c

    return {
        "cpu_single": ("a", cpu_single),
        "mps_resident": ("a", mps_resident),
        "mps_copy": ("a", mps_copy),
        "cpu_bmm": ("b", cpu_bmm),
        "mps_16_launch": ("b", mps_16_launch),
        "mps_bmm": ("b", mps_bmm),
    }


def main():
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--run-id", type=int, choices=range(1, 6))
    p.add_argument("--smoke", action="store_true")
    args = p.parse_args()
    if args.smoke == bool(args.run_id):
        p.error("give either --run-id or --smoke")
    args.sizes, args.reps, args.warmup = (SIZES, 31, 5) if args.run_id else ([16, 64], 3, 1)
    args.seed = 3500 + (args.run_id or 0)
    csv_path = HERE / "raw" / f"run-{args.run_id}.csv"
    if not torch.backends.mps.is_available():
        sys.exit("MPS backend not available")
    if args.run_id:
        if csv_path.exists():
            sys.exit(f"{csv_path.name} exists; the plan keeps every finished run")
        if "AC Power" not in sh(["pmset", "-g", "batt"]):
            sys.exit("refused: not on external power")
        if os.getloadavg()[0] >= MAX_LOAD:
            sys.exit(f"refused: one-minute load average is {os.getloadavg()[0]:.1f}, limit {MAX_LOAD}")
    torch.manual_seed(args.seed)
    rng = random.Random(args.seed)
    dev = torch.device("mps")
    state = host_state(args)

    rows, busy = [], []
    t_start = time.perf_counter()
    for n in args.sizes:
        arms = make_arms(n, dev)
        order = list(arms)
        rng.shuffle(order)
        for pos, name in enumerate(order):
            panel, fn = arms[name]
            cpu0, wall0 = time.process_time(), time.perf_counter()
            samples = timed(fn, args.reps, args.warmup)
            cores = (time.process_time() - cpu0) / (time.perf_counter() - wall0)
            busy.append({"n": n, "arm": name, "cpu_seconds_per_wall_second": round(cores, 3)})
            for rep, s in enumerate(samples):
                rows.append(
                    {
                        "run_id": args.run_id,
                        "n": n,
                        "panel": panel,
                        "arm": name,
                        "arm_order": pos,
                        "rep": rep,
                        "seconds": f"{s:.9e}",
                    }
                )
            print(f"n={n} {name} done", flush=True)
        del arms
        torch.mps.empty_cache()
    state["host_cpu_use"] = busy
    state["load_average_end"] = os.getloadavg()
    state["power_source_end"] = sh(["pmset", "-g", "batt"])
    state["thermal_end"] = sh(["pmset", "-g", "therm"])
    state["elapsed_seconds"] = round(time.perf_counter() - t_start, 2)
    state["timestamp_end"] = (
        dt.datetime.now().astimezone().isoformat(timespec="seconds")
    )

    if args.smoke:
        return print("smoke test finished; nothing written")
    csv_path.parent.mkdir(exist_ok=True)
    with csv_path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    csv_path.with_name(f"run-{args.run_id}.host.json").write_text(
        json.dumps(state, indent=2) + "\n"
    )
    print(f"wrote {csv_path} ({len(rows)} rows) in {state['elapsed_seconds']} s")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Compute every number PLAN.md promises from raw/ and write medians.csv and summary.json."""
import csv
import hashlib
import json
import statistics as st
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNS = (1, 2, 3, 4, 5)
SIZES = (16, 24, 32, 48, 64, 96, 128, 192, 256, 384, 512, 768, 1024, 1536, 2048, 3072)
REPS, BATCH, SMALL = 31, 16, 256
PANEL = {"cpu_single": "a", "mps_resident": "a", "mps_copy": "a", "cpu_bmm": "b", "mps_16_launch": "b", "mps_bmm": "b"}
HOST = {"a": "cpu_single", "b": "cpu_bmm"}
GPU = [arm for arm in PANEL if arm.startswith("mps")]


def load():
    """Return {(run, arm, n): [seconds]} and the host records; stop unless the files hold the plan's design."""
    folder = HERE / "raw"
    extra = {p.name for p in folder.iterdir()} - {f"run-{r}{e}" for r in RUNS for e in (".csv", ".host.json")}
    if extra:
        raise SystemExit(f"files the plan does not name: {sorted(extra)}")
    times, hosts = {}, {}
    script = hashlib.sha256((HERE / "collect.py").read_bytes()).hexdigest()
    for run in RUNS:
        host = json.loads((folder / f"run-{run}.host.json").read_text())
        design = (host["run_id"], tuple(host["sizes"]), host["reps"], host["batch"], host["seed"])
        if design != (run, SIZES, REPS, BATCH, 3400 + run):
            raise SystemExit(f"run {run} departs from the plan: {design}")
        if host["script_sha256"] != script:
            raise SystemExit(f"run {run} came from a different collect.py")
        hosts[run], cells, order = host, {}, {}
        for row in csv.DictReader((folder / f"run-{run}.csv").open()):
            arm, n, value = row["arm"], int(row["n"]), float(row["seconds"])
            if int(row["run_id"]) != run or PANEL[arm] != row["panel"] or not value > 0:
                raise SystemExit(f"run {run}: bad row {row}")
            cells.setdefault((arm, n), []).append((int(row["rep"]), value))
            order.setdefault(n, {}).setdefault(int(row["arm_order"]), set()).add(arm)
        if set(cells) != {(a, n) for a in PANEL for n in SIZES}:
            raise SystemExit(f"run {run}: arms or sizes are missing")
        for (arm, n), got in cells.items():
            if [rep for rep, _ in got] != list(range(REPS)):
                raise SystemExit(f"run {run} {arm} n={n}: repetitions are not 0 to {REPS - 1}")
            times[run, arm, n] = [value for _, value in got]
        if any(sorted(o) != list(range(6)) or any(len(s) != 1 for s in o.values()) for o in order.values()):
            raise SystemExit(f"run {run}: arm order is inconsistent")
    return times, hosts


def lead(gpu, host):
    """First tested size at which the GPU value is lower, and every size at which it is."""
    ahead = [n for n in SIZES if gpu[n] < host[n]]
    first = ahead[0] if ahead else None
    return {"first": first, "stays": bool(ahead) and ahead == [n for n in SIZES if n >= first], "ahead_at": ahead}


def main():
    times, hosts = load()
    by_run = {f: {r: {a: {n: f(times[r, a, n]) for n in SIZES} for a in PANEL} for r in RUNS} for f in (st.median, st.fmean)}
    med = by_run[st.median]
    pooled = {a: {n: st.median([v for r in RUNS for v in times[r, a, n]]) for n in SIZES} for a in PANEL}

    with (HERE / "medians.csv").open("w", newline="") as handle:
        out = csv.writer(handle, lineterminator="\n")
        out.writerow(["run", "arm", "n", "median_seconds", "mean_seconds", "q1_seconds", "q3_seconds"])
        for r in RUNS:
            for a in PANEL:
                for n in SIZES:
                    q1, _, q3 = st.quantiles(times[r, a, n], n=4, method="inclusive")
                    out.writerow([r, a, n] + [f"{v:.9e}" for v in (med[r][a][n], by_run[st.fmean][r][a][n], q1, q3)])

    leads = {}
    for name, f in (("median", st.median), ("mean", st.fmean)):
        leads[name] = {a: {str(r): lead(by_run[f][r][a], by_run[f][r][HOST[PANEL[a]]]) for r in RUNS} for a in GPU}
    small = [n for n in SIZES if n <= SMALL]
    pooled_ratio = {str(n): pooled["mps_16_launch"][n] / pooled["mps_bmm"][n] for n in small}
    run_ratio = {str(r): {str(n): med[r]["mps_16_launch"][n] / med[r]["mps_bmm"][n] for n in small} for r in RUNS}
    every = [v for one in run_ratio.values() for v in one.values()]
    dips = [
        {"run": r, "arm": a, "n": n, "previous_n": p, "drop_fraction": 1 - med[r][a][n] / med[r][a][p]}
        for r in RUNS for a in PANEL for p, n in zip(SIZES, SIZES[1:]) if med[r][a][n] < med[r][a][p]
    ]
    first = {a: [leads["median"][a][str(r)]["first"] for r in RUNS] for a in GPU}
    summary = {
        "study": "34-offload-planned",
        "scripts_sha256": {p: hashlib.sha256((HERE / p).read_bytes()).hexdigest() for p in ("PLAN.md", "collect.py", "analyze.py")},
        "raw_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((HERE / "raw").iterdir())},
        "sizes": SIZES,
        "repetitions": REPS,
        "batch": BATCH,
        "first_lead_by_median": first,
        "leads": leads,
        "batched_leads_at_a_smaller_size_in_every_run": all(
            b is not None and (s is None or b < s) for b, s in zip(first["mps_bmm"], first["mps_16_launch"])
        ),
        "sixteen_calls_over_one_batched_call_up_to_256": {
            "median_over_sizes_of_the_ratio_of_pooled_medians": st.median(pooled_ratio.values()),
            "ratio_of_pooled_medians_by_size": pooled_ratio,
            "by_run_and_size": run_ratio,
            "lowest_single_run_and_size": min(every),
            "highest_single_run_and_size": max(every),
        },
        "sizes_where_the_median_fell": dips,
        "host": {k: sorted({str(h[k]) for h in hosts.values()}) for k in ("cpu_model", "os", "python", "torch_version", "torch_num_threads", "torch_blas_info", "script_sha256", "plan_sha256", "git_commit", "study_folder_changes")},
        "runs": {str(r): {k: hosts[r][k] for k in ("timestamp_start", "timestamp_end", "elapsed_seconds", "load_average_start", "load_average_end")} | {"power_start": hosts[r]["power_source"].splitlines()[0], "power_end": hosts[r]["power_source_end"].splitlines()[0]} for r in RUNS},
        "host_cpu_seconds_per_wall_second": {a: {str(n): [next(u["cpu_seconds_per_wall_second"] for u in hosts[r]["host_cpu_use"] if (u["arm"], u["n"]) == (a, n)) for r in RUNS] for n in SIZES} for a in ("cpu_single", "cpu_bmm")},
    }
    (HERE / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({k: summary[k] for k in ("first_lead_by_median", "batched_leads_at_a_smaller_size_in_every_run")}, indent=1))


if __name__ == "__main__":
    main()

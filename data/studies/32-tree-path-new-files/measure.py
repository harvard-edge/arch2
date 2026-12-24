#!/usr/bin/env python3
"""Measure token distance and tree paths on study 32's files. See PLAN.md.

    measure.py              the single planned run on the files in manifest.csv
    measure.py --validate   the same code on study 09's files, compared with
                            study 09's retained results; writes nothing

The measurement and the draw of different-signal uses are study 09's functions,
imported unchanged. This file adds no cutoff and no pass or fail result.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import random
import statistics
from pathlib import Path

import numpy as np
import pyslang as ps
from pyslang import parsing, syntax

from corpora import CACHE, MANIFEST, NEW, STUDY, m, old
import measure_tree_baseline as base

SEED = 20261224
REPS = 10_000
KEEP = ("related_tree", "unrelated_tree", "pairs_with_baseline", "pairs_outside_module", "unrelated_draws",
        "draws_longer", "draws_tied", "draws_shorter", "nested_pairs_with_baseline", "nested_ratio")


def measure(specs: list[dict], manifest: list[dict], cache: Path, seed: int):
    """One result row per file, plus one receipt row per declaration-use pair."""
    rows, receipts, scopes = [], [], {}
    for spec in specs:
        c = spec["corpus"]
        sm = ps.SourceManager()
        pp = parsing.PreprocessorOptions()
        pp.additionalIncludePaths = [str(cache / d) for d in c.include_dirs]
        pp.predefines = list(c.predefines)
        bag = ps.Bag([pp])
        support, seen = [], set()
        for pattern in () if c.standalone else c.support_globs:
            for f in sorted(cache.glob(pattern)):
                key = str(f.resolve())
                if key not in seen:
                    seen.add(key)
                    support.append((key, syntax.SyntaxTree.fromFile(str(f), sm, bag)))
        for row in (r for r in manifest if r["corpus"] == c.name):
            path = cache / c.checkout / row["source_path"]
            if m.sha256(path) != row["source_sha256"]:
                raise SystemExit(f"hash mismatch: {path}")
            pairs: list[dict] = []
            r = m.measure_file(path, c, cache / c.checkout, support, sm, bag, pairs.append)
            result = base.compare_file(pairs, random.Random(f"{seed}:{row['source_path']}"))
            for name, scope in result["scopes"].items():
                scopes[name] = base.merge_scopes([scopes.get(name, base.empty_scope()), scope])
            if r.parse_errors:
                status = "parse error"
            elif not r.pairs:
                status = "no module or interface" if not r.modules else "no declaration-use pair"
            elif not result["pairs_with_baseline"]:
                status = "no use of a different signal in the same module"
            else:
                status = "compared"
            rows.append({
                "corpus": c.name, "repository_commit": c.commit, "source_path": row["source_path"],
                "source_sha256": row["source_sha256"], "status": status, "tokens": r.tokens, "modules": r.modules,
                "def_use_pairs": r.pairs,
                "mean_token_distance": statistics.fmean(r.token_distances) if r.pairs else None,
                "tree_pairs": len(pairs),
                "mean_tree_distance": statistics.fmean(r.tree_distances) if r.tree_distances else None,
                **{k: result[k] for k in KEEP},
                "ratio": result["unrelated_tree"] / result["related_tree"] if status == "compared" else None,
                "name_refs": r.name_refs, "name_refs_bound": r.name_refs_bound,
                "semantic_errors_in_file": r.semantic_errors, "required_params_set": r.required_params,
            })
            for p in pairs:
                receipts.append({
                    "corpus": c.name, "source_path": row["source_path"], "decl_offset": p["decl_key"][2],
                    "use_offset": p["use_key"][2], "decl_token": p["decl_token"], "use_token": p["use_token"],
                    "tree_edges": p["tree_distance"], "in_one_module": int(base.in_module(p)),
                })
    return rows, receipts, scopes


def interval(values, stat=np.median) -> dict:
    a = np.array(values, dtype=float)
    rng = np.random.default_rng(SEED)
    boots = [stat(a[rng.integers(0, len(a), len(a))]) for _ in range(REPS)]
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return {"files": len(a), "median": float(stat(a)), "ci95": [float(lo), float(hi)]}


def summarize(rows: list[dict], scopes: dict) -> dict:
    measured = [r for r in rows if r["def_use_pairs"] and r["status"] != "parse error"]
    compared = [r for r in rows if r["status"] == "compared"]
    blank = [{k: ("" if v is None else v) for k, v in r.items()} for r in measured]
    share = lambda r, *kinds: sum(r[f"draws_{k}"] for k in kinds) / r["unrelated_draws"]  # noqa: E731
    largest = max(compared, key=lambda r: r["tokens"])
    count = lambda k, rs: sum(r[k] for r in rs)  # noqa: E731
    statuses = {}
    for r in rows:
        statuses[r["status"]] = statuses.get(r["status"], 0) + 1
    return {
        "pyslang": ps.__version__, "seed": SEED, "bootstrap_reps": REPS, "draws_per_pair": base.SAMPLES_PER_PAIR,
        "files_in_run": len(rows), "files_measured": len(measured), "files_compared": len(compared),
        "statuses": statuses,
        "def_use_pairs": count("def_use_pairs", measured), "tree_pairs": count("tree_pairs", measured),
        "pairs_compared": count("pairs_with_baseline", compared),
        "names_bound": count("name_refs_bound", rows) / count("name_refs", rows),
        "semantic_errors": count("semantic_errors_in_file", rows),
        "primary_ratio": interval([r["ratio"] for r in compared]),
        "share_other_uses_no_farther": interval([share(r, "tied", "shorter") for r in compared]),
        "share_other_uses_farther": interval([share(r, "longer") for r in compared]),
        "share_other_uses_tied": interval([share(r, "tied") for r in compared]),
        "ratio_p05_p95": [float(v) for v in np.percentile([r["ratio"] for r in compared], [5, 95])],
        "ratio_by_repository": {c: interval([r["ratio"] for r in compared if r["corpus"] == c])
                                for c in dict.fromkeys(r["corpus"] for r in compared)},
        "ratio_without_largest_file": interval([r["ratio"] for r in compared if r is not largest]),
        "ratio_files_with_10_pairs": interval([r["ratio"] for r in compared if r["pairs_with_baseline"] >= 10]),
        "median_file_path_own": float(np.median([r["related_tree"] for r in compared])),
        "median_file_path_other": float(np.median([r["unrelated_tree"] for r in compared])),
        "pairs_by_common_ancestor": {k: base.describe_scope(v) for k, v in
                                     sorted(scopes.items(), key=lambda kv: -kv[1]["pairs"]) if v["pairs"]},
        "pairs_below_module": base.describe_scope(base.merge_scopes(v for k, v in scopes.items() if k != "module")),
        "token_distance_fit": m.loglog_fit(blank, "mean_token_distance"),
        "tree_path_fit": m.loglog_fit(blank, "mean_tree_distance"),
        "tree_path_range": [min(r["mean_tree_distance"] for r in measured if r["mean_tree_distance"] is not None),
                            max(r["mean_tree_distance"] for r in measured if r["mean_tree_distance"] is not None)],
    }


def text(v) -> str:
    return "" if v is None else (f"{v:.6f}" if isinstance(v, float) else str(v))


def validate(cache: Path) -> None:
    manifest = m.read_manifest()
    specs = old(cache)
    for spec in specs:
        m.ensure_checkout(spec["corpus"], cache, offline=False)
    rows, _, _ = measure(specs, manifest, cache, base.SEED)
    kept = {(r["corpus"], r["source_path"]): r for r in csv.DictReader(base.OUTPUT_CSV.open(encoding="utf-8"))}
    wrong = 0
    for r in rows:
        k = kept[(r["corpus"], r["source_path"])]
        same = (r["status"] == "compared") == (k["status"] == "compared") and r["tokens"] == int(k["tokens"]) \
            and r["tree_pairs"] == int(k["tree_pairs"])
        if same and r["status"] == "compared":
            same = m.fmt(r["ratio"]) == k["ratio"] and all(str(r[d]) == k[d] for d in
                                                         ("draws_longer", "draws_tied", "draws_shorter"))
        wrong += not same
    print(f"validation on study 09's files: {len(rows)} files, {wrong} differ from the retained results")
    if wrong:
        raise SystemExit(1)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--validate", action="store_true")
    if ap.parse_args().validate:
        return validate(STUDY / ".cache" / "study09")
    if (STUDY / "summary.json").exists():
        raise SystemExit("summary.json exists; the plan allows one run")
    manifest = [r for r in csv.DictReader(MANIFEST.open(encoding="utf-8")) if not r["not_measured"]]
    rows, receipts, scopes = measure(NEW, manifest, CACHE, SEED)
    with (STUDY / "by_file.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows({k: text(v) for k, v in r.items()} for r in rows)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(receipts[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(receipts)
    (STUDY / "pairs.csv.gz").write_bytes(gzip.compress(buf.getvalue().encode(), mtime=0))
    summary = summarize(rows, scopes)
    (STUDY / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

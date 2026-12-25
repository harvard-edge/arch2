#!/usr/bin/env python3
"""Score errata by the keyword rules, draw the labeling sample, and summarize.

    analyze.py score     classified.csv, class_orders.json, and sample.csv
    analyze.py summary   summary.json, from the saved labels as well

PLAN.md defines every quantity. There is no cutoff and no merging of classes.
"""
from __future__ import annotations

import csv
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import yaml

HERE = Path(__file__).resolve().parent
SEED = 20261224
PER_CLASS = 25
ORDERS = 2_000
REPS = 10_000
NONE = "No rule matched"
NO_CLASS = "None of these"  # a labeler's answer when no class fits
MEMORY = ("Memory controller and DRAM", "Coherence and on-die or socket fabric",
          "Caches, TLBs, and load-store ordering")
LABELERS = ("labeler_a", "labeler_b")


def read(name: str) -> list[dict]:
    with (HERE / name).open(encoding="utf-8") as fh:
        return list(csv.DictReader(line for line in fh if not line.startswith("#")))


def write(name: str, rows: list[dict]) -> None:
    with (HERE / name).open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def rules() -> list[tuple[str, list[re.Pattern]]]:
    out = []
    for c in yaml.safe_load((HERE / "classification_rules.yml").read_text(encoding="utf-8"))["classes"]:
        patterns = [(p, re.I) for p in c.get("patterns", [])] + [(p, 0) for p in c.get("case_sensitive", [])]
        out.append((c["name"], [
            re.compile(r"(?<![A-Za-z0-9])" + r"[\s-]+".join(re.escape(w) for w in str(p).split())
                       + r"(?:e?s)?(?![A-Za-z0-9])", flags) for p, flags in patterns]))
    return out


def score() -> None:
    bodies = {}
    for line in (HERE / ".cache" / "errata_text.jsonl").open(encoding="utf-8"):
        d = json.loads(line)
        bodies[d["family"], d["erratum_id"]] = d["description"]
    table = rules()
    names = [n for n, _ in table]
    rows = []
    for r in read("errata.csv"):
        hits = lambda text: [n for n, ps in table if any(p.search(text) for p in ps)]  # noqa: E731
        title, body = hits(r["title"]), hits(bodies[r["family"], r["erratum_id"]])
        used = title or body
        rows.append({**r, "rule_class": used[0] if used else NONE,
                     "matched_on": "title" if title else "problem statement" if body else "nothing",
                     "all_matches": "; ".join(used)})
    write("classified.csv", rows)

    # The same errata under random class orders. Titles are still tried first.
    rng = random.Random(SEED)
    sets = Counter(tuple(r["all_matches"].split("; ")) if r["all_matches"] else () for r in rows)
    n = len(rows)
    share = {c: [] for c in names}
    memory, top = [], Counter()
    for _ in range(ORDERS):
        order = names[:]
        rng.shuffle(order)
        rank = {c: i for i, c in enumerate(order)}
        count: Counter = Counter()
        for matched, k in sets.items():
            if matched:
                count[min(matched, key=rank.__getitem__)] += k
        for c in names:
            share[c].append(count[c] / n)
        memory.append(sum(count[c] for c in MEMORY) / n)
        best = max(count.values())
        for c in names:
            top[c] += count[c] == best
    spread = lambda v: {"min": min(v), "p2_5": float(np.percentile(v, 2.5)), "median": float(np.median(v)),  # noqa: E731
                        "p97_5": float(np.percentile(v, 97.5)), "max": max(v)}
    (HERE / "class_orders.json").write_text(json.dumps({
        "orders": ORDERS, "seed": SEED, "errata": n,
        "matched_more_than_one_class": sum(k for s, k in sets.items() if len(s) > 1),
        "largest_class_share": spread([max(share[c][i] for c in names) for i in range(ORDERS)]),
        "orders_in_which_largest": {c: top[c] for c in names if top[c]},
        "memory_system": spread(memory), "classes": {c: spread(share[c]) for c in names}}, indent=2) + "\n",
        encoding="utf-8")

    pools: dict[str, list[dict]] = {}
    for r in rows:
        pools.setdefault(r["rule_class"], []).append(r)
    rng = random.Random(SEED + 1)
    drawn = []
    for c in sorted(pools):
        pool = sorted(pools[c], key=lambda r: (r["family"], r["erratum_id"]))
        drawn += [(r, len(pool), min(PER_CLASS, len(pool))) for r in rng.sample(pool, min(PER_CLASS, len(pool)))]
    rng.shuffle(drawn)
    write("sample.csv", [{"sample_id": f"S{i:03d}", "family": r["family"], "erratum_id": r["erratum_id"],
                          "title": r["title"], "rule_class": r["rule_class"], "class_size": size, "class_drawn": k}
                         for i, (r, size, k) in enumerate(drawn, 1)])
    print(n, "errata;", len(drawn), "sampled")


def kappa(a: list[str], b: list[str]) -> float:
    n = len(a)
    same = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    chance = sum(ca[c] * cb[c] for c in ca) / n**2
    return (same - chance) / (1 - chance)


def summary() -> None:
    rows, sample, orders = read("classified.csv"), read("sample.csv"), json.loads((HERE / "class_orders.json").read_text())
    n = len(rows)
    counts = Counter(r["rule_class"] for r in rows)
    names = [c for c, _ in rules()]
    labels = {who: {r["sample_id"]: r for r in read(f"{who}.csv")} for who in LABELERS}
    for who in LABELERS:
        assert set(labels[who]) == {r["sample_id"] for r in sample}, who
    strata: dict[str, list[dict]] = {}
    for r in sample:
        strata.setdefault(r["rule_class"], []).append(r)

    def estimate(value) -> dict:
        """Stratified estimate of a mean over all errata, with a bootstrap interval.

        Each class was sampled without replacement, so its resampled deviations are
        rescaled by sqrt(k / (k - 1) * (1 - k / K)) for k drawn of K (Rao and Wu 1988).
        A class drawn in full contributes no sampling error.
        """
        rng = np.random.default_rng(SEED)
        point, boots = 0.0, np.zeros(REPS)
        for c, rs in strata.items():
            v = np.array([value(r) for r in rs], dtype=float)
            weight = counts[c] / n
            point += weight * v.mean()
            k, size = len(v), counts[c]
            boots += weight * v.mean()
            if k < size:
                scale = np.sqrt(k / (k - 1) * (1 - k / size))
                boots += weight * scale * (v[rng.integers(0, k, (REPS, k))].mean(axis=1) - v.mean())
        return {"share": float(point), "ci95": [float(x) for x in np.percentile(boots, [2.5, 97.5])]}

    label = lambda who, r: labels[who][r["sample_id"]]["label"]  # noqa: E731
    arithmetic = lambda who, r: labels[who][r["sample_id"]]["arithmetic"] == "yes"  # noqa: E731
    a, b = ([label(w, r) for r in sample] for w in LABELERS)
    kept = lambda who, r: label(who, r) == (NO_CLASS if r["rule_class"] == NONE else r["rule_class"])  # noqa: E731
    classes = {}
    for c in [*names, NO_CLASS]:
        by_rule = NONE if c == NO_CLASS else c
        classes[c] = {
            "rule_count": counts[by_rule], "rule_share": counts[by_rule] / n,
            "orders": orders["classes"].get(c),
            **{w: estimate(lambda r, w=w: label(w, r) == c) for w in LABELERS},
            "sampled": len(strata[by_rule]),
            "sampled_kept_by": {w: sum(kept(w, r) for r in strata[by_rule]) for w in LABELERS},
        }
    out = {
        "errata": n, "documents": len(read("sources.csv")), "sampled": len(sample), "seed": SEED, "bootstrap_reps": REPS,
        "vendors": dict(Counter(r["vendor"] for r in rows)),
        "no_rule_matched": {"count": counts[NONE], "share": counts[NONE] / n},
        "matched_on": dict(Counter(r["matched_on"] for r in rows)),
        "matched_more_than_one_class": orders["matched_more_than_one_class"],
        "largest_by_rule": max(names, key=lambda c: counts[c]),
        "largest_by_labeler": {w: max(names, key=lambda c: classes[c][w]["share"]) for w in LABELERS},
        "largest_class_share_over_orders": orders["largest_class_share"],
        "orders_in_which_largest": orders["orders_in_which_largest"],
        "labelers_agree": estimate(lambda r: label(LABELERS[0], r) == label(LABELERS[1], r)),
        "labelers_agree_in_sample": sum(x == y for x, y in zip(a, b)), "kappa_in_sample": kappa(a, b),
        "rule_kept_by": {w: estimate(lambda r, w=w: kept(w, r)) for w in LABELERS},
        "classes": classes,
        "memory_system": {"rule_share": sum(counts[c] for c in MEMORY) / n, "orders": orders["memory_system"],
                          **{w: estimate(lambda r, w=w: label(w, r) in MEMORY) for w in LABELERS}},
        "arithmetic": {
            **{w: {**estimate(lambda r, w=w: arithmetic(w, r)), "in_sample": sum(arithmetic(w, r) for r in sample)}
               for w in LABELERS},
            "both": sum(all(arithmetic(w, r) for w in LABELERS) for r in sample),
            "either": sum(any(arithmetic(w, r) for w in LABELERS) for r in sample)},
        "status": dict(Counter(r["status"] for r in rows)),
    }
    (HERE / "summary.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    {"score": score, "summary": summary}[sys.argv[1]]()

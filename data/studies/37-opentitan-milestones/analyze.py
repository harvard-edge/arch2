#!/usr/bin/env python3
"""Turn label changes and RTL edits into the timeline, the waits, the returns, and the edit rates.

Usage: python3 analyze.py   (reads and writes derived/; needs numpy)
The label in force is that of the newest version on record. D0/D1 come before "feature complete" (D2);
V0/V1 come before "testing complete" (V2).
"""
import collections
import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

DATA = Path(__file__).resolve().parent / "derived"
D = {"D0": 0, "D1": 1, "D2": 2, "D2S": 3, "D3": 4}
V = {"V0": 0, "V1": 1, "V2": 2, "V2S": 3, "V3": 4}
STAGES = ("before D2", "D2", "D2S", "D3")
PLACEHOLDER = "2608b59314c2a1ce746e915c55778980bea9853a"  # see placeholder_check.csv
SEED, DRAWS = 20261228, 4000


def read(name):
    return list(csv.DictReader((DATA / name).open(encoding="utf-8")))


def write(name, fields, rows):
    with (DATA / name).open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(fields)
        w.writerows(rows)


def when(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(timezone.utc)


def days(a, b):
    return (b - a).total_seconds() / 86400


def stamp(x):
    return x.strftime("%Y-%m-%dT%H:%M:%SZ")


def rank(s):
    return D.get(s["design"], -1), V.get(s["verification"], -1)


def both(s):
    return min(rank(s)) >= 2


source = json.loads((DATA / "source.json").read_text(encoding="utf-8"))
END = when(source["commit_date"])
START = when("2019-10-24T00:00:00Z")  # day of the first label records, checked below
known = set(source["blocks_with_labels"])
placeholders = {r["path"].split("/")[2] for r in read("placeholder_check.csv")
                if r["path"].startswith("hw/ip/") and (r["design"], r["verification"]) == ("D1", "V1")}

# 1. Label in force per block -------------------------------------------------------------------
commits = collections.OrderedDict()
for r in read("label_changes.csv"):
    if r["block"] in known:
        commits.setdefault((r["block"], r["commit"]), []).append(r)
live, spans, void = collections.defaultdict(dict), collections.defaultdict(list), set()
for (b, c), changes in commits.items():
    for r in changes:
        if r["design"] or r["verification"]:
            live[b][r["version"]] = (r["design"], r["verification"])
        else:
            live[b].pop(r["version"], None)
    if c == PLACEHOLDER and b in placeholders:
        void.add(b)
    t = when(changes[0]["date"])
    if live[b]:
        version = max(live[b], key=lambda s: [int(x) if x.isdigit() else -1 for x in s.split(".")])
        design, verification = live[b][version]
        if b in void and (design, verification) == ("D1", "V1"):
            design, verification = spans[b][-1]["design"], spans[b][-1]["verification"]  # keep the last declared label
        else:
            void.discard(b)
    else:
        version = design = verification = ""  # the record left the tree
    spans[b].append(dict(start=t, version=version, design=design, verification=verification, commit=c))
for b in spans:
    for s, later in zip(spans[b], spans[b][1:] + [None]):
        s["end"] = later["start"] if later else END
    spans[b] = [s for s in spans[b] if s["end"] > s["start"]]  # several commits in one second
first_record = min(s[0]["start"] for s in spans.values())
assert START <= first_record < START + timedelta(days=1)


def first(b, test, after=None):
    return next((s["start"] for s in spans[b] if s["design"] and test(rank(s)) and (after is None or s["start"] >= after)), None)


d2 = {b: first(b, lambda k: k[0] >= 2) for b in spans}
v2 = {b: first(b, lambda k: k[1] >= 2) for b in spans}
shown = sorted((b for b in spans if any(both(s) for s in spans[b])), key=lambda b: (d2[b], b))
early = [b for b in shown if days(START, d2[b]) <= 30]
main = [b for b in shown if b not in early]
assert set(main) == {b for b in spans if d2[b] and b not in early and days(d2[b], END) >= 180}
write("timeline.csv", "block start end version design verification state".split(),
      [[b, stamp(s["start"]), stamp(s["end"]), s["version"], s["design"], s["verification"],
        "no record" if not s["design"] else "both" if both(s) else "waiting" if rank(s)[0] >= 2 else "open"]
       for b in shown for s in spans[b]])

# 2. Waits from feature complete to testing complete ----------------------------------------------
rng = np.random.default_rng(SEED)
wait = {b: days(d2[b], v2[b]) for b in shown}
version_at = {b: [next(s["version"] for s in spans[b] if s["start"] == t) for t in (d2[b], v2[b])] for b in shown}
write("waits.csv", "block feature_complete testing_complete days in_median d2_version v2_version".split(),
      [[b, stamp(d2[b]), stamp(v2[b]), round(wait[b], 2), b in main, *version_at[b]] for b in shown])
w = np.array([wait[b] for b in main])


def interval(f, n):
    return [float(x) for x in np.percentile([f(rng.integers(0, n, n)) for _ in range(DRAWS)], [2.5, 97.5])]


years = collections.Counter(v2[b].year for b in main)
top_year, top_n = years.most_common(1)[0]

# 3. Returns after both labels ---------------------------------------------------------------------
returns = []
for b in shown:
    previous = None
    for s in spans[b]:
        if not s["design"]:
            previous = None
            continue
        if previous and both(previous) and not both(s):
            returns.append([b, stamp(s["start"]), previous["version"], previous["design"], previous["verification"],
                            s["version"], s["design"], s["verification"], s["commit"], previous["version"] != s["version"]])
        previous = s
write("returns.csv", "block date old_version old_design old_verification version design verification commit new_version".split(), returns)

# 4. RTL edits by the label in force ---------------------------------------------------------------
edits = [dict(r, t=when(r["date"]), n=int(r["added"]) + int(r["deleted"])) for r in read("rtl_edits.csv")]


def stage(b, t):
    s = next((s for s in reversed(spans[b]) if s["start"] < t), None)  # an edit in the labeling commit counts before it
    if s is None or not s["design"]:
        return None
    return s["design"] if s["design"] in STAGES else "before D2"


time = {g: collections.Counter() for g in STAGES}
for b in main:
    for s in spans[b]:
        if s["design"]:
            time[s["design"] if s["design"] in STAGES else "before D2"][b] += days(s["start"], s["end"])


def tally(bulk=False):
    lines = {g: collections.Counter() for g in STAGES}
    for e in edits:
        if e["block"] in main and (not e["set_aside"] or (bulk and e["set_aside"].startswith("more"))):
            g = stage(e["block"], e["t"])
            if g:
                lines[g][e["block"]] += e["n"]
    return lines


lines, rates = tally(), []
for g in STAGES:
    bs = sorted(time[g])
    k, m = np.array([lines[g][b] for b in bs], float), np.array([time[g][b] for b in bs])
    low, high = interval(lambda i: k[i].sum() / m[i].sum() * 90, len(bs))
    rates.append([g, len(bs), round(m.sum() / 365.25, 2), int(k.sum()), round(k.sum() / m.sum() * 90, 2), round(low, 2), round(high, 2)])
write("edit_rates.csv", "stage blocks block_years lines lines_per_90_days low95 high95".split(), rates)
d3 = sorted(b for b in time["D3"] if time["D3"][b] >= 60)
with_bulk = tally(bulk=True)

# 5. Control: do edits slow at a block's own feature-complete date more than at another block's? ----
by_block = collections.defaultdict(list)
for e in edits:
    if not e["set_aside"]:
        by_block[e["block"]].append((e["t"], e["n"]))
begin = {b: min(e["t"] for e in edits if e["block"] == b) for b in main}


def ratio(dates, width=180):
    logs = []
    for b in main:
        lo, hi = max(begin[b], dates[b] - timedelta(days=width)), min(END, dates[b] + timedelta(days=width))
        before, after = days(lo, dates[b]), days(dates[b], hi)
        if before >= 60 and after >= 60:
            x = sum(n for t, n in by_block[b] if lo < t <= dates[b]) / before
            y = sum(n for t, n in by_block[b] if dates[b] < t <= hi) / after
            logs.append(np.log((y + 0.01) / (x + 0.01)))
    return float(np.exp(np.median(logs)))


own = ratio(d2)
swapped = [ratio(dict(zip(main, (d2[b] for b in rng.permutation(main))))) for _ in range(2000)]

summary = dict(
    commit=source["commit"], last_commit=stamp(END), first_record=stamp(first_record),
    blocks_with_labels=len(spans), blocks_shown=len(shown),
    blocks_not_shown=sorted(set(spans) - set(shown)), blocks_labeled_in_first_month=early, blocks_in_median=len(main),
    wait_days_median=float(np.median(w)), wait_days_ci95=interval(lambda i: np.median(w[i]), len(w)),
    wait_days_quartiles=[float(x) for x in np.percentile(w, [25, 75])], wait_days_min=float(w.min()), wait_days_max=float(w.max()),
    testing_first=int((w < 0).sum()), testing_same_time=int((w == 0).sum()),
    waits_across_versions=sum(version_at[b][0] != version_at[b][1] for b in main),
    waits_over_60_days_shown=sum(x > 60 for x in wait.values()),
    records_ending_early=[b for b in shown if not spans[b][-1]["design"]],
    testing_complete_top_year=top_year, testing_complete_in_top_year=top_n,
    blocks_returned=len({r[0] for r in returns}), returns=len(returns), returns_with_new_version_number=sum(r[-1] for r in returns),
    d3_blocks=len(d3), d3_rates={g: round(sum(lines[g][b] for b in d3) / sum(time[g][b] for b in d3) * 90, 2) for g in STAGES},
    rates_with_bulk_edits={g: round(sum(with_bulk[g].values()) / sum(time[g].values()) * 90, 2) for g in STAGES},
    control=dict(own_date=own, swapped_median=float(np.median(swapped)), p_one_sided=(1 + sum(x <= own for x in swapped)) / 2001),
)
(DATA / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
print(json.dumps(summary, indent=1))
print(*rates, sep="\n")

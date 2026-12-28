#!/usr/bin/env python3
"""Write the submissions table again from the retained catalog source file.

The first version of the table was read from the rendered web page on 2026-08-22, and that page was
not kept. This script replaces it as the record: it reads the catalog file of 2026-07-27 kept in this
folder and rewrites the columns that the catalog supplies. The process columns are not in the catalog
table; they follow the prefix of the run's name and stay as they were. Every value the script writes
is compared with the value it replaces, and differences are printed.

Usage: python3 read_catalog.py
"""
import csv
import hashlib
import io
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "chips_index_7a575614d5.md"
TABLE = HERE.parent / "fig-shuttle-cost-democratization-submissions.csv"
FROM = "github.com/TinyTapeout/tinytapeout_www, chips index at 7a575614d5 (2026-07-27)"

catalog = {}
for line in SOURCE.read_text(encoding="utf-8").splitlines():
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    if len(cells) != 7 or not re.match(r"\[?TT", cells[0]):
        continue
    name = re.match(r"\[?(\w+)", cells[0])[1]
    count = re.match(r"(\d+)", cells[4])
    if count:  # open and canceled runs have no count
        catalog[name] = dict(LaunchDate=cells[1], CloseDate=cells[2], ShuttleHarness=cells[3],
                             SubmittedDesignsCount=int(count[1]), DeliveryStatus=cells[6])

old = list(csv.DictReader(l for l in TABLE.read_text(encoding="utf-8").splitlines() if not l.startswith("#")))
assert {r["RunName"] for r in old} == set(catalog), "the table and the catalog list different runs"
total, new, changes = 0, [], []
for row in old:
    entry = catalog[row["RunName"]]
    total += entry["SubmittedDesignsCount"]
    fresh = dict(row, **{k: str(v) for k, v in entry.items()}, CumulativeDesignsCount=str(total))
    changes += [(row["RunName"], k, row[k], fresh[k]) for k in entry | {"CumulativeDesignsCount": 0} if row[k] != fresh[k]]
    for key in ("SourceURL", "QueryTimestampUTC", "Source"):
        fresh.pop(key, None)
    new.append(dict(fresh, Source=FROM))

out = io.StringIO()
writer = csv.DictWriter(out, fieldnames=list(new[0]), lineterminator="\n")
writer.writeheader()
writer.writerows(new)
TABLE.write_text(out.getvalue(), encoding="utf-8")
print(f"{len(new)} runs, {total} submissions, source sha256 {hashlib.sha256(SOURCE.read_bytes()).hexdigest()}")
print("changed values:", changes or "none")

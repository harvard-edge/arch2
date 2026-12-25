#!/usr/bin/env python3
"""Compare every extracted problem statement with a second PDF reader's text.

The scraper reads Intel entries with PyMuPDF and AMD entries with poppler. This
check reads each with the other one, without the scraper's field code. For each
erratum it finds the extracted statement's opening words after the entry's own
heading and takes the text up to the next field heading. It writes text_check.csv
with one row per erratum:

    same      the two readers agree on every letter and digit
    differs   they do not; both lengths and the first difference are recorded
    not_found the second reader's text has no entry in the expected form

Every statement that is not "same" is then looked up in the text of its own page, in the
order the PDF stores it (pdftotext -raw). text_decisions.csv records the page and decision.
"""
from __future__ import annotations

import csv
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

import fitz

HERE = Path(__file__).resolve().parent
PDF = HERE / ".cache" / "pdf"
FURNITURE = re.compile(
    r"^\s*(\d{1,3}|.*Specification Update.*|Revision Guide for AMD.*|Errata Details|\[Public\]|Product Errata|"
    r"\d{5}\s+Rev.*|Document Number.*|Doc\. No\..*|Reference Number.*|Order Number.*|§+|Send Feedback|Errata|"
    r"(January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4})\s*$", re.I)


def key(family: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "", family)


def letters(text: str) -> str:
    text = text.replace("ﬁ", "fi").replace("ﬂ", "fl").replace("ﬀ", "ff")
    return re.sub(r"[^a-z0-9]", "", text.lower())


def second_reader(vendor: str, pdf: Path) -> str:
    if vendor == "Intel":
        # Crop to the page body, the same region the scraper reads.
        crop = ["-x", "0", "-y", "80", "-W", "612", "-H", "638"]
        text = subprocess.run(["pdftotext", *crop, str(pdf), "-"], check=True, capture_output=True, text=True).stdout
    else:
        with fitz.open(pdf) as doc:
            text = "\n".join(page.get_text() for page in doc)
    return "\n".join(line for line in text.splitlines() if not FURNITURE.match(line))


# Decided by reading the page, because the page text does not contain the statement as one run.
READ = {("Broadwell-EP", "BDF12"): ("16", "accepted", "The page prints the title a second time as the first line of the "
                                    "Problem field, and the statement keeps it.")}


def decisions(rows: list[dict], texts: dict[tuple[str, str], str]) -> list[dict]:
    pages: dict[str, list[str]] = {}
    out = []
    for r in rows:
        if r["result"] == "same":
            continue
        family, eid = r["family"], r["erratum_id"]
        if family not in pages:
            raw = subprocess.run(["pdftotext", "-raw", str(PDF / f"{key(family)}.pdf"), "-"],
                                 check=True, capture_output=True, text=True).stdout
            pages[family] = [letters(p) for p in raw.split("\f")]
        at = [str(i) for i, p in enumerate(pages[family], 1) if letters(texts[family, eid]) in p]
        page, decision, reason = (at[0], "accepted", "The page contains the statement letter for letter.") if at \
            else READ[family, eid]
        out.append({"family": family, "erratum_id": eid, "second_reader": r["result"], "pdf_page": page,
                    "decision": decision, "reason": reason})
    return out


def main() -> None:
    vendors = {r["family"]: r["vendor"] for r in csv.DictReader((HERE / "families.csv").open())}
    entries: dict[str, list[dict]] = {}
    for line in (HERE / ".cache" / "errata_text.jsonl").open(encoding="utf-8"):
        d = json.loads(line)
        entries.setdefault(d["family"], []).append(d)
    rows = []
    for family, items in entries.items():
        vendor = vendors[family]
        text = second_reader(vendor, PDF / f"{key(family)}.pdf")
        start, stop = (("Problem", "Implication") if vendor == "Intel"
                       else ("Description", "Potential Effect on System"))
        blocks = [letters(b) for b in re.findall(
            rf"(?ms)^\s*{start}\s*:?\s*(.*?)^\s*{stop}\b", text)]
        whole = letters(text)
        for d in items:
            mine = letters(d["description"])
            heading = letters(d["erratum_id"] + d["title"])
            status, theirs = "not_found", ""
            if mine in blocks or mine in {b.replace(heading, "") for b in blocks if b[:20] == mine[:20]}:
                status, theirs = "same", mine
            else:
                if mine + letters(stop) in whole:
                    status, theirs = "same", mine
                near = [] if status == "same" else [b for b in blocks if b[:40] == mine[:40]]
                if near:
                    status, theirs = "differs", min(near, key=lambda b: abs(len(b) - len(mine)))
            if status == "same":
                theirs = mine
            at = next((i for i, (a, b) in enumerate(zip(mine, theirs)) if a != b), min(len(mine), len(theirs)))
            rows.append({"family": family, "erratum_id": d["erratum_id"], "result": status,
                         "letters_extracted": len(mine), "letters_second_reader": len(theirs),
                         "extracted_at_difference": "" if status == "same" else mine[max(0, at - 15):at + 25],
                         "second_reader_at_difference": "" if status == "same" else theirs[max(0, at - 15):at + 25]})
    with (HERE / "text_check.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    decided = decisions(rows, {(f, d["erratum_id"]): d["description"] for f, items in entries.items() for d in items})
    with (HERE / "text_decisions.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(decided[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(decided)
    print(Counter(r["result"] for r in rows), Counter(r["reason"] for r in decided))
    for r in rows:
        if r["result"] != "same":
            print(r["family"], r["erratum_id"], r["result"], r["letters_extracted"], r["letters_second_reader"],
                  "|", r["extracted_at_difference"], "|", r["second_reader_at_difference"])


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Fetch the pinned commits and list the files. Measures no distance.

Writes manifest.csv with every .v and .sv file in the folders that corpora.py
names, its SHA-256, and the number of parse errors under the include paths the
measurement will use. A file whose bytes also appear in study 09's manifest, or
earlier in this one, is listed with a reason and is not measured.
"""
from __future__ import annotations

import csv

from corpora import CACHE, MANIFEST, NEW, m


def main() -> None:
    from pyslang import parsing, syntax
    import pyslang as ps

    seen = {r["source_sha256"]: "same bytes as a file in study 09" for r in m.read_manifest()}
    rows = []
    for spec in NEW:
        m.ensure_checkout(spec["corpus"], CACHE, offline=False)
    for spec in NEW:
        c = spec["corpus"]
        root = CACHE / c.checkout
        sm = ps.SourceManager()
        pp = parsing.PreprocessorOptions()
        pp.additionalIncludePaths = [str(CACHE / d) for d in c.include_dirs]
        bag = ps.Bag([pp])
        for path in sorted({p for g in spec["select"] for p in root.glob(g) if p.is_file()}):
            digest = m.sha256(path)
            reason = seen.get(digest, "")
            tree = syntax.SyntaxTree.fromFile(str(path), sm, bag)
            errors = [d for d in tree.diagnostics if d.isError()]
            rows.append({
                "corpus": c.name, "repository_url": c.url, "repository_commit": c.commit,
                "source_path": path.relative_to(root).as_posix(), "source_sha256": digest,
                "source_bytes": path.stat().st_size, "parse_errors": len(errors),
                "first_parse_error": (ps.DiagnosticEngine.reportAll(sm, [errors[0]]).strip().splitlines()[0]
                                      .replace(str(CACHE) + "/", "") if errors else ""),
                "not_measured": reason,
            })
            seen.setdefault(digest, "same bytes as an earlier file in this list")
    with MANIFEST.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    for spec in NEW:
        mine = [r for r in rows if r["corpus"] == spec["corpus"].name]
        bad = [r for r in mine if r["parse_errors"]]
        print(spec["corpus"].name, len(mine), "files,", len(bad), "with parse errors,",
              sum(bool(r["not_measured"]) for r in mine), "duplicates")
        for r in bad[:4]:
            print("   ", r["source_path"], r["first_parse_error"])


if __name__ == "__main__":
    main()

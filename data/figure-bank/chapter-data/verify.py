#!/usr/bin/env python3
"""Check chapter dispositions and SHA-256 bindings for off-manuscript candidates.

Run from the repository root: python data/figure-bank/chapter-data/verify.py

Audit inputs use repository-relative filenames. Bind the candidate README, the
caption and alt text (which may be in the README), code, source files, and each
render. For unusually named raw receipts or pinned metadata, an audit may name
their bound paths in source_inputs. An optional input_manifest may name a
directly bound JSON/YAML file whose inputs, outputs, or files map paths to hashes.
Source interpretation and the independence of the rerun require editorial review.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
BANK = Path("data/figure-bank/chapter-data")
sys.path.insert(0, str(ROOT / "data"))
from validate_evidence_audit import audit_problems


def repo_file(root: Path, name: str) -> Path:
    if not isinstance(name, str) or not name.strip() or Path(name).is_absolute() or ".." in Path(name).parts:
        raise ValueError(f"expected a repository-relative file path, got {name!r}")
    path = root / name
    if not path.resolve().is_relative_to(root) or not path.is_file():
        raise ValueError(f"missing file or path outside repository: {name}")
    return path


def quarto_slugs(chapters: list) -> set[str]:
    if not isinstance(chapters, list):
        raise ValueError("book.chapters must be a list")
    slugs = set()
    for chapter in chapters:
        if isinstance(chapter, dict):
            slugs.update(quarto_slugs(chapter.get("chapters", [])))
            chapter = chapter.get("file", chapter.get("href"))
        if isinstance(chapter, str):
            path = Path(chapter)
            if path.is_relative_to("contents/chapters") and path.suffix == ".qmd":
                slugs.add(path.parent.name)
    return slugs


def checked_files(root: Path, inputs: dict, errors: list[str]) -> set[Path]:
    bound = set()
    for name, expected in inputs.items():
        try:
            if name == "caption":
                raise ValueError("bind the file containing the candidate caption and alt text by its repository path")
            path = repo_file(root, name)
            if not isinstance(expected, str) or not re.fullmatch("[0-9a-f]{64}", expected):
                raise ValueError(f"invalid SHA-256: {name}")
            with path.open("rb") as source:
                actual = hashlib.file_digest(source, "sha256").hexdigest()
            if actual != expected:
                raise ValueError(f"SHA-256 changed: {name}")
            bound.add(path.relative_to(root))
        except (OSError, ValueError) as exc:
            errors.append(str(exc))
    return bound


def likely_source(path: Path) -> bool:
    # A directory or filename designates the receipt's role. The auditor assesses its origin.
    markers = {"raw", "receipt", "receipts", "source", "sources", "upstream", "datasets", "inputs", "recorded"}
    tokens = re.split(r"[./_\-]", path.as_posix().lower())
    return bool(markers.intersection(tokens)) and path.suffix.lower() not in {
        ".py", ".sh", ".r", ".svg", ".png",
    }


def retained_errors(root: Path, package: Path, audit_name: str) -> list[str]:
    path = repo_file(root, audit_name)
    if path.parent != root / "data/audits" or path.suffix not in {".yaml", ".yml"}:
        raise ValueError(f"audit must be a YAML file in data/audits: {audit_name}")
    record = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(record, dict) or not isinstance(record.get("inputs"), dict):
        raise ValueError(f"{audit_name} requires an inputs mapping of paths to SHA-256 digests")
    # Use the common field, verdict, control, rerun and attack rules. Check the
    # off-manuscript file bindings below rather than extracting a Quarto caption.
    inputs = record["inputs"]
    errors = audit_problems(record, path.stem, inputs)
    for field in ("producer", "auditor"):
        if not isinstance(record.get(field), str) or not record[field].strip():
            errors.append(f"{field} must identify the contributor")
    bound = checked_files(root, inputs, errors)
    if "input_manifest" in record:
        manifest_path = repo_file(root, record["input_manifest"])
        if manifest_path.relative_to(root) not in bound:
            errors.append("input_manifest must itself have a matching hash in inputs")
        else:
            manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
            maps = [manifest[k] for k in ("inputs", "outputs", "files") if isinstance(manifest, dict) and k in manifest]
            if not maps or not all(isinstance(m, dict) for m in maps):
                errors.append("input_manifest requires path-to-hash mappings under inputs, outputs or files")
            else:
                for bindings in maps:
                    bound.update(checked_files(root, bindings, errors))

    local = {p for p in bound if p.is_relative_to(package)}
    readme = package / "README.md"
    if readme not in bound:
        errors.append(f"bind the candidate recommendation: {readme}")
    for suffix in (".png", ".svg", ".pdf"):
        if not any(p.suffix.lower() == suffix and not likely_source(p) for p in local):
            errors.append(f"bind a candidate {suffix} render")
    if not any(p.suffix.lower() in {".py", ".r", ".sh", ".ipynb", ".jl"} for p in bound):
        errors.append("bind an extraction or analysis script")
    sources = record.get("source_inputs", [])
    if not isinstance(sources, list) or not all(isinstance(s, str) and Path(s) in bound for s in sources):
        errors.append("source_inputs must list hash-bound raw receipts or pinned metadata")
    elif not sources and not any(likely_source(p) for p in bound):
        errors.append("bind a raw source receipt or pinned source metadata (identify unusual paths in source_inputs)")
    # Only read candidate prose, including separately bound caption/alt files.
    words = []
    for p in local:
        if p == readme or (p.suffix.lower() in {".md", ".txt", ".yml", ".yaml", ".json", ".qmd"} and
                           re.search(r"caption|alt", p.stem, re.I)):
            body = (root / p).read_text(encoding="utf-8").strip()
            if body:
                words.extend((p.stem, body))
    language = "\n".join(words)
    if not re.search(r"\bcaption\b|fig-cap\b", language, re.I) or not re.search(r"\balt\b|alternative text", language, re.I):
        errors.append("bind the labeled candidate caption and alt text in the README or caption/alt files")
    return errors


def check(root: Path) -> tuple[list[str], Counter]:
    root = root.resolve()
    config = yaml.safe_load((root / "book/_quarto.yml").read_text(encoding="utf-8"))
    slugs = quarto_slugs(config["book"]["chapters"])
    if not slugs:
        raise ValueError("book/_quarto.yml contains no chapter sources")
    index = json.loads((root / BANK / "dispositions.json").read_text(encoding="utf-8"))
    if not isinstance(index, dict) or not isinstance(index.get("chapters"), list):
        raise ValueError("dispositions.json requires a chapters list")
    errors, seen, counts = [], set(), Counter()
    for row in index["chapters"]:
        if not isinstance(row, dict) or not isinstance(row.get("slug"), str) or row["slug"] not in slugs:
            errors.append(f"unknown chapter record: {row!r}")
            continue
        slug = row["slug"]
        if slug in seen:
            errors.append(f"{slug}: duplicate chapter record")
            continue
        seen.add(slug)
        package = BANK / slug
        status = row.get("status")
        if status not in ("retained", "no-plot", "withheld"):
            errors.append(f"{slug}: unknown status {status!r}")
            continue
        counts[status] += 1
        try:
            readme = repo_file(root, str(package / "README.md")).read_text(encoding="utf-8")
            if not any(line.strip() and not line.lstrip().startswith("#") for line in readme.splitlines()):
                errors.append(f"{slug}: README must explain the recommendation, gap, or reason for withholding")
            if status == "retained":
                errors.extend(f"{slug}: {e}" for e in retained_errors(root, package, row.get("audit")))
        except (OSError, ValueError, TypeError, yaml.YAMLError) as exc:
            errors.append(f"{slug}: {exc}")
    errors.extend(f"{slug}: missing chapter record" for slug in sorted(slugs - seen))
    return errors, counts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=ROOT, help="repository root (defaults to this checkout)")
    args = parser.parse_args()
    try:
        errors, counts = check(args.root)
    except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError) as exc:
        parser.exit(1, f"FAIL {exc}\n")
    for error in errors:
        print(f"FAIL {error}", file=sys.stderr)
    if errors:
        return 1
    print("Chapter records and file hashes match:", ", ".join(f"{counts[s]} {s}" for s in ("retained", "no-plot", "withheld")))
    return 0


if __name__ == "__main__":
    sys.exit(main())

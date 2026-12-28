"""Check contract blocks that follow book/config/outline-template.yml.

Each block is YAML inside a Quarto comment directly after the heading it belongs to:
one CHAPTER block, one SECTION block for every section except the exempt ones, and a
SUBSECTION block for every subsection.

``book/config/contracts.lock.yml`` holds a hash of every approved block. A block that no longer
matches is reported, so a contract cannot change without anyone noticing. After the author
approves a change, ``python3 -m cli.contract_template lock`` records the new hashes.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

TEMPLATE_PATH = (
    Path(__file__).resolve().parents[1] / "book" / "config" / "outline-template.yml"
)
LOCK_PATH = TEMPLATE_PATH.with_name("contracts.lock.yml")
CHAPTERS = TEMPLATE_PATH.parents[1] / "contents" / "chapters"
KINDS = {1: "chapter", 2: "section", 3: "subsection"}
BLOCK_RE = re.compile(r"^\s*<!--#\s*(CHAPTER|SECTION|SUBSECTION) CONTRACT\s*$")
HEADING_RE = re.compile(r"^(#{1,3}) (.*?)\s*(?:\{[^{}]*\})?\s*$")

Problem = tuple[str, int, str]


@lru_cache(maxsize=1)
def load_template() -> dict[str, Any]:
    return yaml.safe_load(TEMPLATE_PATH.read_text(encoding="utf-8"))


def _field_problems(field: dict[str, Any], value: Any) -> list[str]:
    name, form = field["name"], field["form"]
    if form in ("list", "parts", "refs"):
        if value == "none" and field.get("none_allowed"):
            return []
        if not isinstance(value, list) or not value:
            return [f"{name} must be a nonempty list"]
        entries = value
    else:
        if not isinstance(value, str) or not value.strip():
            return [f"{name} is empty"]
        entries = [value]
    problems = []
    if form == "parts" and not field["min_items"] <= len(entries) <= field["max_items"]:
        problems.append(
            f"{name} has {len(entries)} parts and needs "
            f"{field['min_items']} to {field['max_items']}"
        )
    if form == "refs":
        if any(type(entry) is not int for entry in entries):
            problems.append(f"{name} must list whole numbers")
        return problems
    for entry in entries:
        text = str(entry).strip()
        limit = field.get("max_words")
        if limit and len(text.split()) > limit:
            problems.append(
                f"{name} has {len(text.split())} words and may have {limit}"
            )
        if form == "question" and not text.endswith("?"):
            problems.append(f"{name} must end with a question mark")
        if form in ("sentence", "parts") and (
            not text.endswith(".") or re.search(r"[.?!]\s+[A-Z]", text)
        ):
            problems.append(f"{name} must be one sentence that ends with a period")
    return problems


def _parse_block(kind: str, body: str) -> tuple[dict[str, Any], list[str]]:
    try:
        data = yaml.safe_load(body)
    except yaml.YAMLError as error:
        return {}, [f"is not valid YAML ({getattr(error, 'problem', error)})"]
    if not isinstance(data, dict):
        return {}, ["has no fields"]
    fields = load_template()[kind]["fields"]
    names = [field["name"] for field in fields]
    problems = []
    if list(data) != names:
        problems.append("must have exactly these fields in order: " + ", ".join(names))
    for field in fields:
        if field["name"] in data:
            problems.extend(_field_problems(field, data[field["name"]]))
    return data, problems


def block_hashes(lines: list[str]) -> list[dict[str, str]]:
    """Return the heading, kind, and content hash of each block, in order.

    The hash covers the heading and the parsed fields, so rewrapping a block or changing the
    comment lines inside it does not count as a change.
    """
    found = []
    heading = ""
    index = 0
    while index < len(lines):
        if match := BLOCK_RE.match(lines[index]):
            start = index
            while index + 1 < len(lines) and "-->" not in lines[index]:
                index += 1
            try:
                data = yaml.safe_load("\n".join(lines[start + 1 : index]))
            except yaml.YAMLError:
                data = None
            content = json.dumps([heading, data], ensure_ascii=False, default=str)
            found.append(
                {
                    "heading": heading,
                    "kind": match[1].lower(),
                    "sha256": hashlib.sha256(content.encode()).hexdigest(),
                }
            )
        elif match := HEADING_RE.match(lines[index]):
            heading = match[2]
        index += 1
    return found


def lock_problems(path: Path, lines: list[str]) -> list[Problem]:
    """Return a problem for each block that differs from the approved one."""
    if not LOCK_PATH.exists():
        return []
    approved = yaml.safe_load(LOCK_PATH.read_text(encoding="utf-8"))["chapters"]
    if path.stem not in approved:
        return []
    now = {(b["kind"], b["heading"]): b["sha256"] for b in block_hashes(lines)}
    then = {(b["kind"], b["heading"]): b["sha256"] for b in approved[path.stem]}
    problems: list[Problem] = []
    for key in {**then, **now}:
        if now.get(key) != then.get(key):
            what = (
                "is missing"
                if key not in now
                else "was never approved"
                if key not in then
                else "differs from the approved version"
            )
            problems.append(
                ("contract-changed", 1, f"{key[0]} contract '{key[1]}' {what}")
            )
    if not problems and list(now) != list(then):
        problems.append(("contract-changed", 1, "the approved order has changed"))
    return problems


def write_lock() -> int:
    """Record the hash of every block now in the chapters. Run only after approval."""
    chapters = {
        path.stem: block_hashes(path.read_text(encoding="utf-8").splitlines())
        for path in sorted(CHAPTERS.glob("*/*.qmd"))
    }
    LOCK_PATH.write_text(
        "# Hashes of the approved contract blocks, written by\n"
        "# python3 -m cli.contract_template lock\n"
        + yaml.safe_dump({"chapters": chapters}, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    return sum(len(blocks) for blocks in chapters.values())


def template_problems(lines: list[str]) -> list[Problem]:
    """Return (code, line, message) for each way the file departs from the template."""
    problems: list[Problem] = []
    headings: list[tuple[int, str, str]] = []
    blocks: dict[int, tuple[int, str, str]] = {}
    in_code = False
    last_heading: int | None = None
    index = 0
    while index < len(lines):
        line = lines[index]
        if line.strip().startswith(("```", "~~~")):
            in_code = not in_code
            last_heading = None
        elif not in_code and (match := BLOCK_RE.match(line)):
            start = index
            while index + 1 < len(lines) and "-->" not in lines[index]:
                index += 1
            body = "\n".join(lines[start + 1 : index])
            if last_heading is None or last_heading in blocks:
                problems.append(
                    (
                        "contract-misplaced",
                        start + 1,
                        f"{match[1]} CONTRACT must directly follow its own heading",
                    )
                )
            else:
                blocks[last_heading] = (start + 1, match[1].lower(), body)
        elif not in_code and "<!--" in line:
            while index + 1 < len(lines) and "-->" not in lines[index]:
                index += 1
        elif not in_code and (match := HEADING_RE.match(line)):
            headings.append((index + 1, KINDS[len(match[1])], match[2]))
            last_heading = index + 1
        elif line.strip():
            last_heading = None
        index += 1

    exempt = set(load_template()["section"]["exempt"])
    chapter: dict[str, Any] = {}
    questions: set[str] = set()
    supplied: set[int] = set()
    section_ends: list[tuple[int, Any]] = []
    subsection_count = 0
    section_line = 0
    in_exempt = False
    for lineno, kind, title in headings:
        if kind != "subsection":
            if subsection_count == 1:
                problems.append(
                    (
                        "contract-single-subsection",
                        section_line,
                        "a section has either no subsections or at least two",
                    )
                )
            subsection_count, section_line = 0, lineno
            in_exempt = kind == "section" and title in exempt
        if in_exempt:
            continue
        subsection_count += kind == "subsection"
        if lineno not in blocks:
            problems.append(
                (
                    f"missing-{kind}-contract",
                    lineno,
                    f"heading '{title}' needs a {kind.upper()} CONTRACT directly after it",
                )
            )
            continue
        start, block_kind, body = blocks[lineno]
        if block_kind != kind:
            problems.append(
                (
                    "contract-wrong-kind",
                    start,
                    f"a {kind} heading carries a {block_kind.upper()} CONTRACT",
                )
            )
            continue
        data, found = _parse_block(kind, body)
        problems.extend(
            (f"contract-{kind}", start, f"{kind.upper()} CONTRACT {problem}")
            for problem in found
        )
        question = str(data.get("Question", "")).strip()
        if question and question in questions:
            problems.append(
                ("contract-repeated-question", start, f"question repeated: {question}")
            )
        questions.add(question)
        if kind == "chapter":
            chapter = data
            continue
        if kind == "section":
            section_ends.append((start, data.get("Leads to")))
        if kind == "section" and isinstance(data.get("Supplies"), list):
            answer = chapter.get("Answer")
            count = len(answer) if isinstance(answer, list) else 0
            for part in data["Supplies"]:
                if type(part) is int and 1 <= part <= count:
                    supplied.add(part)
                else:
                    problems.append(
                        (
                            "contract-invalid-supplies",
                            start,
                            f"Supplies names part {part}, but the chapter answer has {count}",
                        )
                    )
    if subsection_count == 1:
        problems.append(
            (
                "contract-single-subsection",
                section_line,
                "a section has either no subsections or at least two",
            )
        )
    if section_ends and chapter.get("Leads to") != section_ends[-1][1]:
        problems.append(
            (
                "contract-chapter-ending",
                section_ends[-1][0],
                "the last section must lead to the same question as the chapter",
            )
        )
    answer = chapter.get("Answer")
    if isinstance(answer, list):
        for part in range(1, len(answer) + 1):
            if part not in supplied:
                problems.append(
                    (
                        "contract-unsupplied-part",
                        1,
                        f"no section supplies part {part} of the chapter answer",
                    )
                )
    return problems


if __name__ == "__main__":
    if sys.argv[1:] != ["lock"]:
        raise SystemExit("usage: python3 -m cli.contract_template lock")
    print(f"{write_lock()} approved blocks recorded in {LOCK_PATH.name}")

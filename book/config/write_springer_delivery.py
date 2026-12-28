#!/usr/bin/env python3
"""Write springer-delivery.yml: each chapter's abstract and keywords for Springer.

The abstract is the paragraph a reader sees between the question box and the
first section. The keywords come from springer-keywords.yml. Run it again after
either changes; it rewrites the whole file and stops without writing if a
chapter breaks a rule that ./arch2 check delivery applies.

    python3 book/config/write_springer_delivery.py [--out FILE]
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

CONFIG_DIR = Path(__file__).resolve().parent
CHAPTERS_DIR = CONFIG_DIR.parent / "contents" / "chapters"
MAX_WORDS = 200
KEYWORD_RANGE = range(3, 7)


def chapter_abstract(source: str) -> str:
    """Return the one paragraph between the question box and the first section."""
    text = re.sub(r"<!--.*?-->", "", source, flags=re.DOTALL)
    opening = re.split(r"^## ", text, maxsplit=1, flags=re.MULTILINE)[0]
    box = re.search(r"^:::+ *\{\.callout-crux\}.*?^:::+ *$", opening, re.M | re.S)
    if not box:
        raise ValueError("no question box before the first section")
    paragraphs = re.split(r"\n\s*\n", opening[box.end() :].strip())
    if len(paragraphs) != 1 or not paragraphs[0]:
        raise ValueError(
            f"expected one paragraph after the question box, found {len(paragraphs)}"
        )
    abstract = " ".join(paragraphs[0].split())
    if re.search(r"[@$`{}\[\]]|:::", abstract):
        raise ValueError("the abstract holds a citation, reference, math, or markup")
    abstract = re.sub(r"(\*{1,2})(\S(?:.*?\S)?)\1", r"\2", abstract)
    words = len(abstract.split())
    if words > MAX_WORDS:
        raise ValueError(f"the abstract has {words} words; Springer allows {MAX_WORDS}")
    return abstract


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--out", type=Path, default=CONFIG_DIR / "springer-delivery.yml"
    )
    args = parser.parse_args()

    keywords = yaml.safe_load(
        (CONFIG_DIR / "springer-keywords.yml").read_text(encoding="utf-8")
    )
    entries: dict[str, dict[str, object]] = {}
    problems: list[str] = []
    for path in sorted(CHAPTERS_DIR.glob("[0-9][0-9]-*/[0-9][0-9]-*.qmd")):
        try:
            abstract = chapter_abstract(path.read_text(encoding="utf-8"))
        except ValueError as error:
            problems.append(f"{path.stem}: {error}")
            continue
        words = keywords.get(path.stem) or []
        if len(words) not in KEYWORD_RANGE:
            problems.append(
                f"{path.stem}: {len(words)} keywords; Springer asks for 3 to 6"
            )
        entries[path.stem] = {"abstract": abstract, "keywords": words}
    if not entries:
        problems.append(f"no chapters found in {CHAPTERS_DIR}")
    if problems:
        print("nothing written:\n  " + "\n  ".join(problems), file=sys.stderr)
        return 1

    header = (
        "# Written by write_springer_delivery.py. Do not edit: change the chapter's\n"
        "# opening paragraph or springer-keywords.yml, then run the script again.\n"
    )
    body = yaml.safe_dump(
        {"chapters": entries}, sort_keys=False, allow_unicode=True, width=88
    )
    args.out.write_text(header + body, encoding="utf-8")
    print(f"wrote {len(entries)} chapters to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

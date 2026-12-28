"""Write www/questions.qmd, the page of questions the book answers.

The page lists the question each chapter and section answers, its short answer, and the question it
leads to. All of it is read from the contract comments in the chapter files, so the page cannot
drift from the book. Run ``python3 book/scripts/generate_questions_page.py`` after a contract or
heading changes, or with ``--check`` to report a stale page.
"""

from __future__ import annotations

import html
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CHAPTERS = ROOT / "book" / "contents" / "chapters"
PAGE = ROOT / "www" / "questions.qmd"
HEADING = re.compile(r"^(#{1,2}) (.*?)\s*(?:\{([^{}]*)\})?\s*$")
START = re.compile(r"^\s*<!--#\s*(CHAPTER|SECTION) CONTRACT\s*$")

INTRO = """---
pagetitle: "Questions - Architecture 2.0"
description: "The question each chapter and section of Architecture 2.0 answers, with a short answer and a link."
format:
  html:
    page-layout: custom
    toc: false
---

::: {.site-wrap}

```{=html}
<header class="site-masthead">
  <span class="pill">Architecture 2.0</span>
</header>

<section class="site-hero">
  <div class="hub-kicker">The book</div>
  <h1>The Questions This Book Answers</h1>
</section>
```

Each chapter of *Architecture 2.0* answers one question, and each of its sections answers part of it.
Use this page to find where a topic is covered, or to follow the argument from the first question to
the last. The line under each answer gives the question that comes next.
"""


def entries(path: Path) -> list[dict[str, str]]:
    """Return the headings of a chapter that carry a contract, with its fields."""
    lines = path.read_text(encoding="utf-8").splitlines()
    found: list[dict[str, str]] = []
    title = label = ""
    index = 0
    while index < len(lines):
        if match := HEADING.match(lines[index]):
            title = match[2]
            anchor = re.search(r"#([\w-]+)", match[3] or "")
            label = anchor[1] if anchor else ""
        elif START.match(lines[index]):
            start = index + 1
            while "-->" not in lines[index]:
                index += 1
            data = yaml.safe_load("\n".join(lines[start:index]))
            found.append({"title": title, "label": label, **data})
        index += 1
    return found


def text(value: object) -> str:
    return html.escape(" ".join(str(value).split()), quote=False)


def page() -> str:
    parts = [INTRO]
    chapters = [(path, entries(path)) for path in sorted(CHAPTERS.glob("*/*.qmd"))]
    parts.append(
        "\n".join(
            f"{number}. [{found[0]['title']}](#chapter-{number})"
            for number, (_, found) in enumerate(chapters, start=1)
        )
        + "\n"
    )
    for number, (path, (chapter, *sections)) in enumerate(chapters, start=1):
        url = f"/book/contents/chapters/{path.parent.name}/"
        parts.append(
            f"## {number}. {chapter['title']} {{#chapter-{number}}}\n\n"
            f"**[{text(chapter['Question'])}]({url})**\n\n"
            + "\n".join(f"- {text(item)}" for item in chapter["Answer"])
            + "\n"
        )
        for order, section in enumerate(sections, start=1):
            link = f"{url}#{section['label']}" if section["label"] else url
            parts.append(
                f"### {number}.{order} {section['title']}\n\n"
                f"**[{text(section['Question'])}]({link})**\n\n"
                f"{text(section['Answer'])}\n\n"
                f"*{text(section['Leads to'])}*\n"
            )
    parts.append(":::\n")
    return "\n".join(parts)


def main() -> int:
    content = page()
    if "--check" in sys.argv[1:]:
        if PAGE.exists() and PAGE.read_text(encoding="utf-8") == content:
            return 0
        print("www/questions.qmd is stale; run generate_questions_page.py")
        return 1
    PAGE.write_text(content, encoding="utf-8")
    print(f"wrote {PAGE.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

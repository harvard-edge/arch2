"""Verify multiline Quarto HTML contract comment stripping and chunked contract validation."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

import cli.book as book
import cli.contract_template as contract_template

VALID_CHAPTER = """\
# Demo Chapter {#sec-demo}

<!--# CHAPTER CONTRACT
Answer:
  Distinguish SRAM cache latency from Chapter 2 interconnect bounds cleanly.
Assumes:
  The reader understands basic latency accounting.
Argument:
  Start from the core bottleneck, then bound the transfer overhead so teams do not chase
  crucial micro-optimizations — without tripping prose lint.
Leaves out:
  - Building execution harnesses
-->

Opening prose defines static random-access memory (SRAM) cleanly.

<!--# SECTION CONTRACT
Purpose:
  Explain the first mechanism cleanly.
Establishes:
  - Mechanism A and its boundary
Leaves out:
  - Second mechanism (handled in another chapter)
-->
## First Section {#sec-first}

Static random-access memory (SRAM) works here, as discussed in @sec-other.
"""

OTHER_CHAPTER = """\
# Other Chapter {#sec-other}

Some prose.
"""

QUESTION_CHAPTER = """\
# Cache Design {#sec-cache}

<!--# CHAPTER CONTRACT
Question: >-
  How do we choose
  a cache?
Answer:
  - "Measure the hit rate."
  - "Check timing."
Leaves out: Memory controllers.
-->

<!--# SECTION CONTRACT
Question: What does the trace show?
Answer: >-
  The trace gives the
  hit rate.
Supplies: [1]
Reader can: Estimate the hit rate.
-->
## Trace Analysis {#sec-trace}

<!--# SECTION CONTRACT
Question: >-
  Which cache meets the deadline?
Answer: Compare the delay with the clock period.
Supplies: [1, 2]
Teaches:
  - "Timing checks"
-->

## Timing

## Open Questions {#sec-open}

## Summary
"""


def _contract_codes(tmp_path: Path, text: str) -> list[str]:
    path = tmp_path / "demo.qmd"
    path.write_text(text, encoding="utf-8")
    return [f.code for f in book.contract_findings([path], all_label_paths=[path])]


def test_question_contracts_accept_both_teaching_fields_and_end_matter(
    tmp_path: Path,
) -> None:
    assert _contract_codes(tmp_path, QUESTION_CHAPTER) == []


def test_question_contracts_accept_word_limits(tmp_path: Path) -> None:
    text = QUESTION_CHAPTER.replace("What does the trace show?", "word " * 15 + "why?")
    text = text.replace("Compare the delay with the clock period.", "word " * 40)
    assert _contract_codes(tmp_path, text) == []


@pytest.mark.parametrize(
    ("before", "after", "code"),
    [
        ("How do we choose\n  a cache?", "", "incomplete-chapter-contract"),
        ("Answer:\n  -", "Notes:\n  -", "incomplete-chapter-contract"),
        ("Answer:\n  -", "Answer: scalar\n  -", "incomplete-chapter-contract"),
        ('  - "Check timing."', '  - ""', "incomplete-chapter-contract"),
        ("Question: What does the trace show?", "", "contract-section-question"),
        ("show?", "show.", "contract-section-question"),
        (
            "What does the trace show?",
            "word " * 16 + "why?",
            "contract-section-question",
        ),
        (
            "What does the trace show?",
            "How do we choose a cache?",
            "contract-repeated-question",
        ),
        (
            "Answer: Compare the delay with the clock period.",
            "",
            "contract-section-answer",
        ),
        (
            "Compare the delay with the clock period.",
            "word " * 41,
            "contract-section-answer",
        ),
        ("Reader can: Estimate the hit rate.", "", "incomplete-section-contract"),
        ('Teaches:\n  - "Timing checks"', "Teaches: []", "incomplete-section-contract"),
        ("Supplies: [1]", "", "contract-invalid-supplies"),
        ("Supplies: [1]", "Supplies: []", "contract-invalid-supplies"),
        ("[1, 2]", "[1]", "contract-unsupplied-part"),
        ("## Timing", "Intervening prose.\n## Timing", "missing-section-contract"),
        ("## Summary", "## Summary of Results", "missing-section-contract"),
        ("Timing checks", "Timing -- checks", "contract-illegal-double-hyphen"),
        ("Timing checks", "Timing checks in @sec-missing", "contract-undefined-ref"),
    ],
)
def test_question_contract_failures(
    tmp_path: Path, before: str, after: str, code: str
) -> None:
    assert code in _contract_codes(tmp_path, QUESTION_CHAPTER.replace(before, after))


@pytest.mark.parametrize(
    "value", ["[0]", "[-1]", "[3]", "[1.5]", "[true]", "['1']", "[1, x]"]
)
def test_supplies_requires_existing_integer_parts(tmp_path: Path, value: str) -> None:
    text = QUESTION_CHAPTER.replace("[1]", value)
    assert _contract_codes(tmp_path, text) == ["contract-invalid-supplies"]


ABSTRACT = "A larger cache can miss its deadline. This chapter shows how to choose."

TEMPLATE_CHAPTER = f"""\
# Cache Design {{#sec-cache}}

<!--# CHAPTER CONTRACT
Question: >-
  How do we choose a cache?
Answer:
  - >-
    Measure the hit rate.
  - >-
    Check the timing.
Abstract: >-
  The problem, the approach, and the limits.
Assumes: >-
  The reader knows what a cache does.
Principle:
  - >-
    Compare the whole access path.
Lighthouse: >-
  The glasses need a memory that several tasks share.
Argument: >-
  The hit rate comes first because it decides which delays matter.
Leads to: >-
  We have a cache. What should it be connected to?
Leaves out:
  - >-
    Memory controllers.
-->

{ABSTRACT}

## Trace Analysis {{#sec-trace}}

<!--# SECTION CONTRACT
Question: >-
  What does the trace show?
Answer: >-
  The trace gives the hit rate.
Leads to: >-
  We know the hit rate. Is the cache fast enough?
Supplies: [1]
Builds: >-
  A trace shows which accesses hit.
Teaches: none
Reader can: >-
  Estimate the hit rate.
-->

Prose.

## Timing

<!--# SECTION CONTRACT
Question: >-
  Which cache meets the deadline?
Answer: >-
  The one whose delay fits the clock period.
Leads to: >-
  We have a cache. What should it be connected to?
Supplies: [2]
Builds: >-
  The hit rate says which delays matter.
Teaches:
  - >-
    Timing checks
Reader can: >-
  Check a cache against a clock.
-->

### Delay

<!--# SUBSECTION CONTRACT
Question: >-
  How long does an access take?
Answer: >-
  It takes the delay of the slowest path.
-->

### Clock

<!--# SUBSECTION CONTRACT
Question: >-
  Does the delay fit the clock?
Answer: >-
  It fits when it is shorter than the period.
-->

## Open Questions

## Summary
"""


def test_template_chapter_passes(tmp_path: Path) -> None:
    assert _contract_codes(tmp_path, TEMPLATE_CHAPTER) == []


@pytest.mark.parametrize(
    ("before", "after", "code"),
    [
        (ABSTRACT, "", "chapter-abstract"),
        (ABSTRACT, ABSTRACT + "\n\nA second paragraph.", "chapter-abstract"),
        (ABSTRACT, "word " * 201, "chapter-abstract"),
        (ABSTRACT, ABSTRACT + " See @sec-trace.", "chapter-abstract"),
        (ABSTRACT, ABSTRACT + " It is a *bank*.", "chapter-abstract"),
        (ABSTRACT, ABSTRACT + " ![Map](map.svg)", "chapter-abstract"),
        (
            "Assumes: >-\n  The reader knows what a cache does.\n",
            "",
            "contract-chapter",
        ),
        ("  - >-\n    Check the timing.\n", "", "contract-chapter"),
        ("What should it be connected to?", "What now?", "contract-chapter-ending"),
        ("Supplies: [2]", "Supplies: [3]", "contract-invalid-supplies"),
        ("Supplies: [2]", "Supplies: [1]", "contract-unsupplied-part"),
        ("the trace show?", "the trace show.", "contract-section"),
        ("What does the trace", "word " * 16 + "the trace", "contract-section"),
        ("gives the hit rate.", "gives a rate. It helps.", "contract-section"),
        ("Does the delay fit", "word " * 14 + "delay fit", "contract-subsection"),
        (
            "What does the trace show?",
            "How do we choose a cache?",
            "contract-repeated-question",
        ),
        ("### Clock\n", "", "contract-single-subsection"),
        ("## Timing\n", "## Timing\n\nProse first.\n", "contract-misplaced"),
        ("## Timing\n", "## Timing\n\nProse first.\n", "missing-section-contract"),
        ("## Summary", "## Summary of Results", "missing-section-contract"),
        (
            "SUBSECTION CONTRACT\nQuestion: >-\n  How",
            "SECTION CONTRACT\nQuestion: >-\n  How",
            "contract-wrong-kind",
        ),
        ("Timing checks", "Timing -- checks", "contract-illegal-double-hyphen"),
        ("Timing checks", "Checks in @sec-missing", "contract-undefined-ref"),
    ],
)
def test_template_chapter_failures(
    tmp_path: Path, before: str, after: str, code: str
) -> None:
    assert before in TEMPLATE_CHAPTER
    text = TEMPLATE_CHAPTER.replace(before, after, 1)
    assert code in _contract_codes(tmp_path, text)


def test_unapproved_contract_changes_are_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    chapters = tmp_path / "chapters"
    (chapters / "demo").mkdir(parents=True)
    path = chapters / "demo" / "demo.qmd"
    path.write_text(TEMPLATE_CHAPTER, encoding="utf-8")
    monkeypatch.setattr(contract_template, "CHAPTERS", chapters)
    monkeypatch.setattr(contract_template, "LOCK_PATH", tmp_path / "lock.yml")
    assert contract_template.write_lock() == 5

    def changes(text: str) -> list[str]:
        found = contract_template.lock_problems(path, text.splitlines())
        return [message for _, _, message in found]

    assert changes(TEMPLATE_CHAPTER) == []
    # Rewrapping a block, a comment line inside it, and edited prose are not changes.
    same = TEMPLATE_CHAPTER.replace("  The trace gives", "  The\n  trace gives")
    same = same.replace("SECTION CONTRACT\n", "SECTION CONTRACT\n# A label\n")
    assert changes(same.replace("Prose.", "Other prose.")) == []
    edited = TEMPLATE_CHAPTER.replace("gives the hit rate", "gives the miss rate")
    assert changes(edited) == [
        "section contract 'Trace Analysis' differs from the approved version"
    ]
    renamed = TEMPLATE_CHAPTER.replace("### Clock", "### Period")
    assert changes(renamed) == [
        "subsection contract 'Clock' is missing",
        "subsection contract 'Period' was never approved",
    ]


def test_contract_forms_cannot_mix(tmp_path: Path) -> None:
    old_section = VALID_CHAPTER[VALID_CHAPTER.index("<!--# SECTION CONTRACT") :]
    new_section = QUESTION_CHAPTER[QUESTION_CHAPTER.index("<!--# SECTION CONTRACT") :]
    for text in (
        QUESTION_CHAPTER + old_section,
        VALID_CHAPTER + new_section,
        QUESTION_CHAPTER.replace("Supplies: [1]", "Supplies: [1]\nPurpose: Explain."),
        QUESTION_CHAPTER.replace("Leaves out:", "Assumes: Timing.\nLeaves out:"),
    ):
        assert "mixed-contract-forms" in _contract_codes(tmp_path, text)


def test_old_contracts_still_require_end_matter_blocks(tmp_path: Path) -> None:
    assert _contract_codes(tmp_path, VALID_CHAPTER + "\n## Summary\n") == [
        "missing-section-contract"
    ]


def test_site_scans_ignore_contract_comments(tmp_path: Path) -> None:
    page = tmp_path / "index.html"
    html = """\
<!--# SECTION CONTRACT
Question: What is the limit?
Answer: See @sec-trace for a delay > 1 ns.
Supplies: [1]
Teaches:
  - "Timing"
-->
<h2>Timing</h2>
"""
    page.write_text(html, encoding="utf-8")
    assert book._visible_html_text(html).strip() == "Timing"
    assert book.html_unresolved_findings(tmp_path) == []
    page.write_text(html + "<p>@sec-trace</p>", encoding="utf-8")
    assert book.html_unresolved_findings(tmp_path)


@pytest.mark.skipif(shutil.which("quarto") is None, reason="Quarto is not installed")
@pytest.mark.parametrize("target", ["html", "latex"])
def test_contracts_are_invisible_in_rendered_prose(target: str) -> None:
    result = subprocess.run(
        ["quarto", "pandoc", "--from", "markdown", "--to", target],
        input=QUESTION_CHAPTER,
        text=True,
        capture_output=True,
        check=True,
    )
    visible = (
        book._visible_html_text(result.stdout) if target == "html" else result.stdout
    )
    assert "Trace Analysis" in visible
    assert "Timing" in visible
    assert "hit rate" not in visible
    assert "Supplies:" not in visible
    assert "Timing checks" not in visible


def test_multiline_html_comments_are_invisible_to_prose_and_ref_validators(
    tmp_path: Path,
) -> None:
    demo = tmp_path / "demo.qmd"
    other = tmp_path / "other.qmd"
    demo.write_text(VALID_CHAPTER, encoding="utf-8")
    other.write_text(OTHER_CHAPTER, encoding="utf-8")

    assert book.structural_reference_findings(demo) == []
    assert book.prose_style_findings([demo]) == []
    assert book.abbreviations_findings([demo]) == []
    assert book.undefined_ref_findings([demo, other]) == []


def test_line_numbers_remain_exact_after_multiline_comment(tmp_path: Path) -> None:
    content = (
        "# Title {#sec-t}\n"
        "<!--#\n"
        "Chapter 99 inside a comment\n"
        "SRAM inside a comment\n"
        "-->\n"
        "Real prose referencing Chapter 2 directly.\n"
    )
    path = tmp_path / "linecheck.qmd"
    path.write_text(content, encoding="utf-8")

    findings = book.structural_reference_findings(path)
    assert len(findings) == 1
    assert findings[0].code == "raw-structure-reference"
    assert findings[0].location.endswith(":6")


def test_contract_findings_passes_valid_contracts(tmp_path: Path) -> None:
    demo = tmp_path / "demo.qmd"
    other = tmp_path / "other.qmd"
    demo.write_text(VALID_CHAPTER, encoding="utf-8")
    other.write_text(OTHER_CHAPTER, encoding="utf-8")

    assert book.contract_findings([demo], all_label_paths=[demo, other]) == []


def test_contract_findings_flags_missing_broken_and_double_hyphen_contracts(
    tmp_path: Path,
) -> None:
    other = tmp_path / "other.qmd"
    other.write_text(OTHER_CHAPTER, encoding="utf-8")

    bad = tmp_path / "bad.qmd"
    bad.write_text(
        "# Bad Chapter {#sec-bad}\n\n"
        "<!--# CHAPTER CONTRACT\n"
        "Answer:\n"
        "  Short -- illegal double hyphen and @sec-nonexistent.\n"
        "-->\n\n"
        "## Missing Contract Section\n\n"
        "Body text.\n",
        encoding="utf-8",
    )

    findings = book.contract_findings([bad], all_label_paths=[bad, other])
    codes = {f.code for f in findings}
    assert "incomplete-chapter-contract" in codes
    assert "missing-section-contract" in codes
    assert "contract-undefined-ref" in codes
    assert "contract-illegal-double-hyphen" in codes

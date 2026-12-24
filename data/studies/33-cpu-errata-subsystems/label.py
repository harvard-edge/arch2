#!/usr/bin/env python3
"""Have two models label the sample. Saves every prompt and every raw reply.

    label.py labeler_a | labeler_b

An earlier Claude session wrote the keyword rules; labeler_b is a different Claude
model in a session that sees none of that, and labeler_a is from another vendor. A prompt holds an erratum's sample id,
title, problem statement, and implication. It never holds the rule's answer, the
other model's answer, or the word patterns. Each request goes to labels/<who>/
as NN.prompt.txt, the untouched reply as NN.reply.txt, and the request's command,
times, and exit code as NN.json. A reply that does not name every requested
erratum once with an allowed class is kept, and the same prompt is sent again.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
BATCH = 20
TRIES = 3
COMMANDS = {
    "labeler_a": ["codex", "exec", "--skip-git-repo-check", "-s", "read-only", "-m", "gpt-6.2-sol",
                  "-c", "model_reasoning_effort=high", "--color", "never", "-"],
    "labeler_b": ["claude", "-p", "--model", "claude-sonnet-5-6", "--effort", "high", "--tools", "",
                  "--setting-sources", "", "--strict-mcp-config", "--no-session-persistence",
                  "--system-prompt", "You label technical text. Reply only with the JSON you are asked for."],
}
PROMPT = """You are labeling published processor errata by the part of the processor whose logic is wrong.

Read each erratum below. Choose exactly one class from this list, using the class descriptions.

{classes}
- None of these: the text does not show which part is wrong, or it is a part the list omits.

If an erratum could fit two classes, choose the one whose logic is wrong, not the one that merely observes or triggers the fault. When the fault is in how an event is counted, traced, logged, or reported, the counting, tracing, or reporting logic is what is wrong.

Also answer "yes" or "no" for arithmetic: does the defect change how the processor computes an integer, floating-point, or vector result?

Do not use any tool, file, or website. Work only from the text here. Reply with a JSON array and nothing else. Each element is
{{"id": "S001", "label": "<class name exactly as written>", "arithmetic": "yes" or "no", "why": "<one short sentence>"}}

{items}
"""


def main() -> None:
    who = sys.argv[1]
    classes = [(c["name"], " ".join(c["description"].split()))
               for c in yaml.safe_load((HERE / "classification_rules.yml").read_text(encoding="utf-8"))["classes"]]
    allowed = {n for n, _ in classes} | {"None of these"}
    text = {(d["family"], d["erratum_id"]): d for d in
            map(json.loads, (HERE / ".cache" / "errata_text.jsonl").open(encoding="utf-8"))}
    sample = list(csv.DictReader((HERE / "sample.csv").open(encoding="utf-8")))
    folder = HERE / "labels" / who
    folder.mkdir(parents=True, exist_ok=True)

    def ask(number: int) -> list[dict]:
        rows = sample[number * BATCH:(number + 1) * BATCH]
        items = "\n\n".join(
            f"[{r['sample_id']}] {text[r['family'], r['erratum_id']]['title']}\n"
            f"Problem: {text[r['family'], r['erratum_id']]['description']}\n"
            f"Implication: {text[r['family'], r['erratum_id']]['implication']}" for r in rows)
        prompt = PROMPT.format(classes="\n".join(f"- {n}: {d}" for n, d in classes), items=items)
        for attempt in range(1, TRIES + 1):
            stem = folder / f"{number:02d}-{attempt}"
            if Path(f"{stem}.json").exists():
                raise SystemExit(f"{stem}.json exists; the plan allows one labeling run")
            command = COMMANDS[who]
            started = dt.datetime.now(dt.timezone.utc)
            with tempfile.TemporaryDirectory() as empty:  # nothing of the study is in reach
                done = subprocess.run(command, cwd=empty, input=prompt, capture_output=True, text=True)
            Path(f"{stem}.prompt.txt").write_text(prompt, encoding="utf-8")
            Path(f"{stem}.reply.txt").write_text(done.stdout, encoding="utf-8")
            problem, labels = "", []
            try:
                labels = json.loads(re.search(r"\[\s*\{.*\}\s*\]", done.stdout, re.S).group(0))
                if [x["id"] for x in labels] != [r["sample_id"] for r in rows]:
                    problem = "ids differ from the request"
                elif any(x["label"] not in allowed or x["arithmetic"] not in ("yes", "no") for x in labels):
                    problem = "a value outside the allowed list"
            except (AttributeError, ValueError, KeyError, TypeError) as error:
                problem = f"unreadable reply: {error}"
            Path(f"{stem}.json").write_text(json.dumps({
                "command": command, "started_utc": started.isoformat(),
                "seconds": round((dt.datetime.now(dt.timezone.utc) - started).total_seconds(), 1),
                "exit_code": done.returncode, "problem": problem,
                "stderr_tail": done.stderr[-600:]}, indent=2) + "\n", encoding="utf-8")
            if not problem:
                return labels
        raise SystemExit(f"batch {number}: no usable reply in {TRIES} tries")

    batches = range((len(sample) + BATCH - 1) // BATCH)
    with ThreadPoolExecutor(5) as pool:
        got = [x for labels in pool.map(ask, batches) for x in labels]
    with (HERE / f"{who}.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["sample_id", "label", "arithmetic", "why"])
        w.writerows([x["id"], x["label"], x["arithmetic"], " ".join(str(x.get("why", "")).split())] for x in got)
    print(who, len(got), "labels from", len(batches), "requests")


if __name__ == "__main__":
    main()

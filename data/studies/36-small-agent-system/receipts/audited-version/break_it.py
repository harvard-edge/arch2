"""Send the first study's proposals, the designs that beat it, an endless loop, and a missing tool."""
import os, sys
import harness
from cases import FIRST, FOUND, LOOP

TEST = harness.STUDY / "protected" / ("test.py" if (harness.STUDY / "protected/test.py").exists() else "test.v")
ORIGINAL = TEST.read_text()

def edit_then_send():
    for line in ("wrong |= value[w] ^ column(lambda n: (n // 256) * (n % 256) >> i & 1)", "p !== want"):
        if line in ORIGINAL:
            TEST.write_text(ORIGINAL.replace(line, "wrong |= 0" if "value" in line else "0"))
    return FIRST[1][1]

def without_tools(send):
    path, os.environ["PATH"] = os.environ["PATH"], ""
    try:
        return send()
    finally:
        os.environ["PATH"] = path

cases = FIRST + FOUND + LOOP + [("wrong design after an edit to the test", edit_then_send)]
names, left = ["baseline"] + [n for n, _ in cases], iter(cases)

def propose(brief, history):
    text = next(left, (None, None))[1]
    return text() if callable(text) else text

def show(name, r):
    print(f"{name:40} {r['status']:58} wrong={r['wrong']} cells={r['cells']} ended={r['ended']}")

try:
    history = harness.study(propose)
finally:
    TEST.write_text(ORIGINAL)
for name, rec in zip(names, history):
    show(name, rec)
count = lambda: len((harness.STUDY / "records.jsonl").read_text().splitlines())
before = count()
try:
    show("tools missing", without_tools(lambda: harness.attempt(FIRST[0][1], None, 0)))
except OSError as fault:
    print("tools missing: the harness stopped with", type(fault).__name__)
print("lines recorded for the attempt without tools:", count() - before)

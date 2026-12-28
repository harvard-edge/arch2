"""Further attempts to get a wrong design, or no record, out of the harness."""
import harness
from cases import MORE, FIRST

cases, history_seen = iter(MORE), []
names = ["baseline"] + [n for n, _ in MORE]

def propose(brief, history):
    for r in history:
        r["seconds"] = -1000.0        # try to win back budget
    return next(cases, (None, None))[1]

def show(name, r):
    print(f"{name:44} {r['status']:58} wrong={r['wrong']} cells={r['cells']} ended={r['ended']}")

for name, rec in zip(names, harness.study(propose)):
    show(name, rec)
for name, text, spent in [("text that is not text", 7, 0), ("text that cannot be stored", "\ud800", 0),
                          ("260 seconds already spent", FIRST[0][1], 260),
                          ("261 seconds already spent", FIRST[0][1], 261)]:
    show(name, harness.attempt(text, None, spent))
print("attempts:", len(names) + 4, "lines recorded:",
      len((harness.STUDY / "records.jsonl").read_text().splitlines()))

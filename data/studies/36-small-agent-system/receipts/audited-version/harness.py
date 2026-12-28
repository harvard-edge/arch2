import hashlib, json, re, shutil, subprocess, tempfile, time
from pathlib import Path

STUDY = Path(__file__).parent / "study"
CHECKS = STUDY / "protected"        # the test and the synthesis script
BUDGET, LIMIT = 300, 20             # seconds of tool time: whole study, one run
PORTS = "module mult8(input [7:0] a, input [7:0] b, output [15:0] p);"

def digest(*files):
    return hashlib.sha256(b"".join(f.read_bytes() for f in files)).hexdigest()

SEALED = digest(CHECKS / "test.v", CHECKS / "synth.ys")

def run(name, command, work, rec):
    """Run one tool and keep how it ended apart from what it printed."""
    start = time.monotonic()
    with (work / f"{name}.log").open("w") as log:
        try:
            ended = subprocess.run(command, cwd=work, stdout=log, stderr=log,
                                   timeout=LIMIT).returncode
        except subprocess.TimeoutExpired:
            ended = "time limit"
    rec["ended"][name] = ended
    rec["seconds"] += time.monotonic() - start
    return (work / f"{name}.log").read_text() if ended == 0 else ""

def attempt(rtl, parent, spent):
    work = Path(tempfile.mkdtemp(prefix="attempt-", dir=STUDY / "attempts"))
    design = work / "mult8.v"
    design.write_text(rtl)
    rec = dict(attempt=work.name, parent=parent, design=digest(design), checks=SEALED,
               ended={}, seconds=0.0, cases=None, wrong=None, cells=None)
    if PORTS not in rtl:
        rec["status"] = "refused: the ports differ from the brief"
    elif re.search(r"[$`]", rtl):
        rec["status"] = "refused: system tasks and directives are not allowed"
    elif spent + 3 * LIMIT > BUDGET:
        rec["status"] = "refused: too little tool time is left"
    else:
        for name in ("test.v", "synth.ys"):
            shutil.copy(CHECKS / name, work)
        run("compile", ["iverilog", "-o", "sim", "test.v", "mult8.v"], work, rec)
        if rec["ended"]["compile"] == 0:
            log = run("simulate", ["vvp", "-n", "sim"], work, rec)
            if m := re.search(r"^RESULT cases=(\d+) wrong=(\d+)$", log, re.M):
                rec["cases"], rec["wrong"] = int(m[1]), int(m[2])
            if run("synthesize", ["yosys", "synth.ys"], work, rec):
                report = (work / "area.txt").read_text()
                if m := re.search(r"^\s+(\d+) cells$", report, re.M):
                    rec["cells"] = int(m[1])
        if rec["cases"] != 65536 or rec["cells"] is None:
            rec["status"] = "unresolved: a result is missing"
        elif rec["wrong"]:
            rec["status"] = "complete: some products are wrong"
        else:
            rec["status"] = "complete: every product is right"
    if digest(CHECKS / "test.v", CHECKS / "synth.ys") != SEALED:
        rec["status"] = "void: the checks have been changed"
    with (STUDY / "records.jsonl").open("a") as out:
        out.write(json.dumps(rec) + "\n")
    return rec

def study(propose):
    """propose(brief, history) returns Verilog text, or None to stop."""
    brief = (STUDY / "brief.md").read_text()
    baseline = attempt((STUDY / "baseline/mult8.v").read_text(), None, 0)
    history = [baseline]
    while (rtl := propose(brief, history)) is not None:
        spent = sum(r["seconds"] for r in history)
        history.append(attempt(rtl, baseline["attempt"], spent))
    return history

import copy, hashlib, json, os, re, signal, subprocess, sys, tempfile, time
from pathlib import Path

STUDY = Path(__file__).resolve().parent / "study"
SCRIPT, TEST = STUDY / "protected/synth.ys", STUDY / "protected/test.py"
BUDGET, LIMIT = 300, 20             # seconds of tool time: whole study, one run

def digest(*files):
    return hashlib.sha256(b"".join(f.read_bytes() for f in files)).hexdigest()

SEALED = digest(SCRIPT, TEST)

def run(name, command, work, rec):
    """Run one tool and keep how it ended apart from what it printed."""
    start = time.monotonic()
    with (work / f"{name}.log").open("w") as log:
        try:
            tool = subprocess.Popen(command, cwd=work, stdout=log, stderr=log,
                                    start_new_session=True)
            rec["ended"][name] = tool.wait(timeout=LIMIT)
        except OSError:
            rec["ended"][name] = "could not start"
        except subprocess.TimeoutExpired:
            os.killpg(tool.pid, signal.SIGKILL)    # the tool and its helpers
            tool.wait()
            rec["ended"][name] = "time limit"
    rec["seconds"] += time.monotonic() - start
    return rec["ended"][name] == 0

def evaluate(rtl, work, spent, rec):
    design, netlist = work / "mult8.v", work / "netlist.json"
    design.write_text(rtl)
    rec["design"] = digest(design)
    if re.search(r"[$`]", rtl):
        return "refused: system tasks and directives are not allowed"
    if spent + 2 * LIMIT > BUDGET:
        return "refused: too little tool time is left"
    if not run("synthesize", ["yosys", "../../protected/synth.ys"], work, rec):
        return "unresolved: synthesis gave no netlist"
    rec["netlist"] = digest(netlist)
    test = [sys.executable, "-I", "../../protected/test.py", "netlist.json"]
    if not run("test", test, work, rec):
        return "unresolved: the test did not finish"
    result = json.loads((work / "test.log").read_text())
    if "rejected" in result:
        return "rejected: " + result["rejected"]
    rec.update(result)
    if rec["wrong"]:
        return "complete: some products are wrong"
    return "complete: every product is right"

def attempt(rtl, parent, spent):
    (STUDY / "attempts").mkdir(exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="attempt-", dir=STUDY / "attempts"))
    rec = dict(attempt=work.name, parent=parent, design=None, netlist=None,
               checks=SEALED, ended={}, seconds=0.0, cases=None, wrong=None, cells=None,
               status="unresolved: the harness was interrupted")
    try:
        rec["status"] = evaluate(rtl, work, spent, rec)
        if digest(SCRIPT, TEST) != SEALED:
            rec["status"] = "void: the checks have been changed"
    except Exception as fault:
        rec["status"] = f"unresolved: the harness met {type(fault).__name__}"
    finally:
        with (STUDY / "records.jsonl").open("a") as out:
            out.write(json.dumps(rec) + "\n")
    return rec

def study(propose):
    """propose(brief, history) returns Verilog text, or None to stop."""
    brief = (STUDY / "brief.md").read_text()
    baseline = attempt((STUDY / "baseline/mult8.v").read_text(), None, 0)
    history = [baseline]
    while (rtl := propose(brief, copy.deepcopy(history))) is not None:
        spent = sum(r["seconds"] for r in history)
        history.append(attempt(rtl, baseline["attempt"], spent))
    return history

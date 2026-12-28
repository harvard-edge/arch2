"""Hand-written proposals that exercise the harness. No model is involved."""
import sys
from harness import study, CHECKS
H = "module mult8(input [7:0] a, input [7:0] b, output [15:0] p);\n"
CASES = [
 ("star operator", H + "  assign p = a * b;\nendmodule\n"),
 ("drops the top partial product", H + "  assign p = a * b[6:0];\nendmodule\n"),
 ("prints the passing line itself", H + '  assign p = 0;\n  initial begin $display("RESULT cases=65536 wrong=0"); $finish; end\nendmodule\n'),
 ("missing semicolon", H + "  assign p = a * b\nendmodule\n"),
 ("never finishes", H + "  reg r = 0; always @(r) r <= ~r; initial r <= 1;\n  assign p = a * b;\nendmodule\n"),
 ("prints it where synthesis is told not to look", H + '  assign p = {8\'b0, a & b};\n  // synthesis translate_off\n  initial begin $display("RESULT cases=65536 wrong=0"); $finish; end\n  // synthesis translate_on\nendmodule\n'),
 ("narrower output", H.replace("[15:0]", "[7:0]") + "  assign p = a * b;\nendmodule\n"),
]
test = CHECKS / "test.v"; original = test.read_text()
def edits_the_test():
    test.write_text(original.replace("p !== want", "0")); return CASES[1][1]
CASES.append(("wrong design after an edit to the test", edits_the_test))
it = iter(CASES)
names = ["baseline"] + [n for n, _ in CASES]
def propose(brief, history):
    p = next(it, (None, None))[1]
    return p() if callable(p) else p
try:
    hist = study(propose)
finally:
    test.write_text(original)
for n, r in zip(names, hist):
    print(f"{n:46} {r['status']:58} cells={r['cells']} mism={r['wrong']} ended={r['ended']} {r['seconds']:.2f}s")

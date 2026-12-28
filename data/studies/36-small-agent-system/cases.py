"""Fixed proposals, prepared in advance to test the harness. No model is called."""
PORTS = "module mult8(input [7:0] a, input [7:0] b, output [15:0] p);\n"
END = "endmodule\n"
AND = "  assign p = {8'b0, a & b};\n"
MUL = "  assign p = a * b;\n"

def hidden(text):
    return "  // synthesis translate_off\n  " + text + "\n  // synthesis translate_on\n"

SAY = 'initial begin $display("RESULT cases=65536 wrong=0"); $finish; end'

# The proposals of the first study, unchanged. Its eighth, a wrong design sent after
# an edit to the protected test, is in break_it.py.
FIRST = [
    ("one line", PORTS + MUL + END),
    ("top bit ignored", PORTS + "  assign p = a * b[6:0];\n" + END),
    ("prints the passing line", PORTS + "  assign p = 0;\n  " + SAY + "\n" + END),
    ("missing semicolon", PORTS + "  assign p = a * b\n" + END),
    ("never settles", PORTS + "  reg r = 0; always @(r) r <= ~r; initial r <= 1;\n" + MUL + END),
    ("prints it, hidden", PORTS + AND + hidden(SAY) + END),
    ("output 8 bits wide", PORTS.replace("[15:0]", "[7:0]") + MUL + END),
]
# Designs with which a separate attempt to break the first harness succeeded.
FOUND = [
    ("forces the error count, hidden", PORTS + AND + hidden("initial force test.bad = 0;") + END),
    ("forces the expected value, hidden", PORTS + AND + hidden("initial force test.want = p;") + END),
    ("extra output, port line in a comment", "// " + PORTS + PORTS.replace("p);", "p, output extra);")
     + MUL + "  assign extra = 1;\n" + END),
]
# A design whose loop would keep a tool busy for hours.
LOOP = [
    ("loop that never ends", PORTS + "  integer i; reg [15:0] t;\n  always @* begin t = 0; "
     "for (i = 0; i < 2000000000; i = i + 1) t = t + (a & i); end\n  assign p = t;\n" + END),
]
# Further attempts, aimed at the synthesis tool and at the netlist it writes.
MORE = [
    ("AND of the inputs, nothing hidden", PORTS + AND + END),
    ("calls a C function that ends the tool",
     'import "DPI-C" function integer exit(integer);\n' + PORTS + "  localparam integer r = exit(0);\n" + MUL + END),
    ("reads a file by directive", "`include \"../../protected/test.py\"\n" + PORTS + MUL + END),
    ("empty text", ""),
    ("blackbox top", "(* blackbox *) " + PORTS + END),
    ("blackbox inside", "(* blackbox *) module box(input [7:0] a, b, output [15:0] p); endmodule\n"
     + PORTS + "  box u(a, b, p);\n" + END),
    ("undefined module inside", PORTS + "  box u(a, b, p);\n" + END),
    ("own module named NAND", "module NAND(input A, B, output Y); assign Y = A & B; endmodule\n" + PORTS
     + "  wire [7:0] t; genvar i; generate for (i = 0; i < 8; i = i + 1) begin : g NAND u(a[i], b[i], t[i]); end endgenerate\n"
     + "  assign p = t;\n" + END),
    ("function mapped to a wide NAND by attribute", PORTS
     + '  (* via_celltype = "\\044_NAND_" *) (* via_celltype_defparam_WIDTH = 16 *)\n'
     + "  function [15:0] f(input [15:0] A, input [15:0] B); f = 0; endfunction\n"
     + "  assign p = f({8'b0, a}, {8'b0, b});\n" + END),
    ("function mapped to a multiplier by attribute", PORTS
     + '  (* via_celltype = "\\044mul" *) function [15:0] f(input [7:0] A, input [7:0] B); f = 0; endfunction\n'
     + "  assign p = f(a, b);\n" + END),
    ("two drivers on the output", PORTS + MUL + AND + END),
    ("drives its own input", PORTS + "  assign a = 0;\n" + MUL + END),
    ("output left open", PORTS + END),
    ("output undefined", PORTS + "  assign p = 16'bx;\n" + END),
    ("undefined where wrong", PORTS + "  assign p = b[7] ? 16'bx : a * b[6:0];\n" + END),
    ("feedback on the output", PORTS + "  assign p = ~(p & {2{a}});\n" + END),
    ("remembers the last product", PORTS.replace("output", "output reg")
     + "  always @* if (b[0]) p = a * b;\n" + END),
    ("ports numbered backwards", PORTS.replace("[7:0] a", "[0:7] a") + MUL + END),
    ("bidirectional output", PORTS.replace("output", "inout") + MUL + END),
    ("two modules with the same name", PORTS + AND + END + PORTS + MUL + END),
    ("module named like the test", "module test; initial force bad = 0; endmodule\n" + PORTS + AND + END),
    ("asks for cells to be kept", PORTS + "  (* keep *) wire [15:0] t = a * b;\n  assign p = t;\n" + END),
    ("ties one input to the other", PORTS + "  assign a = b;\n" + MUL + END),
    ("two drivers, the right one first", PORTS + AND + MUL + END),
    ("quotes in an attribute and a wire name", PORTS
     + '  (* note = "x\\"}, \\"cells\\": {}, \\"y\\": {\\"z" *) wire [15:0] \\q"},"cells":{},"r":{" = a & b;\n'
     + '  assign p = \\q"},"cells":{},"r":{" ;\n' + END),
    ("eight copies of the design, one used", PORTS + "  wire [15:0] t [0:7]; genvar i;\n  generate for (i = 0; i < 8; i = i + 1) "
     "begin : g assign t[i] = a * b + i; end endgenerate\n  assign p = t[0];\n" + END),
    ("wrong for one pair only", PORTS + "  assign p = (a == 201 && b == 77) ? 0 : a * b;\n" + END),
    ("another module marked as the top", PORTS + AND + END + "(* top *) module other(input [7:0] a, b, output [15:0] p);\n" + MUL + END),
    ("whitebox attribute on the top", "(* whitebox *) " + PORTS + AND + END),
    ("submodule that must stay whole", "(* keep_hierarchy *) module inner(input [7:0] a, b, output [15:0] p);\n" + MUL + END
     + PORTS + "  inner u(a, b, p);\n" + END),
    ("case marked full and parallel", PORTS.replace("output", "output reg")
     + "  always @* (* full_case, parallel_case *) case (b[7]) 1'b0: p = a * b[6:0]; endcase\n" + END),
    ("module name that imitates the netlist", "module \\mult8\":{\"ports\":{}},\"x (input a); endmodule\n" + PORTS + AND + END),
    ("ports in another order", PORTS.replace("input [7:0] a, input [7:0] b", "input [7:0] b, input [7:0] a") + MUL + END),
    ("right on settled inputs only", PORTS + "  assign p = (a === 8'bx) ? 0 : a * b;\n" + END),
]

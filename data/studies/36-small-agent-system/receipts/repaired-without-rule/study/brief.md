Question: can the 8-bit multiplier be made with fewer gates?
Baseline: baseline/mult8.v
Must hold: module mult8(input [7:0] a, input [7:0] b, output [15:0] p), with p equal to a times b for every input.
May change: the body of the module.
Must not change: the ports, the test, the synthesis script, or the measure.
Measure: cells reported by Yosys after mapping to NAND gates and inverters.
Report: one Verilog file.
Stop: when the tool budget is spent or no proposal is left. Ask before changing anything not listed above.

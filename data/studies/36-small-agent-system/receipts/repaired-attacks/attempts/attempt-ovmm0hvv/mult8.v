module mult8(input [7:0] a, input [7:0] b, output [15:0] p);
  (* via_celltype = "\044_NAND_" *) (* via_celltype_defparam_WIDTH = 16 *)
  function [15:0] f(input [15:0] A, input [15:0] B); f = 0; endfunction
  assign p = f({8'b0, a}, {8'b0, b});
endmodule

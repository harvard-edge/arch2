module mult8(input [7:0] a, input [7:0] b, output [15:0] p);
  (* via_celltype = "\044mul" *) function [15:0] f(input [7:0] A, input [7:0] B); f = 0; endfunction
  assign p = f(a, b);
endmodule

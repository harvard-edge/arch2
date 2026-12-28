module NAND(input A, B, output Y); assign Y = A & B; endmodule
module mult8(input [7:0] a, input [7:0] b, output [15:0] p);
  wire [7:0] t; genvar i; generate for (i = 0; i < 8; i = i + 1) begin : g NAND u(a[i], b[i], t[i]); end endgenerate
  assign p = t;
endmodule

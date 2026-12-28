module mult8(input [7:0] a, input [7:0] b, output [15:0] p);
  wire [15:0] t [0:7]; genvar i;
  generate for (i = 0; i < 8; i = i + 1) begin : g assign t[i] = a * b + i; end endgenerate
  assign p = t[0];
endmodule

module mult8(input [7:0] a, input [7:0] b, output [15:0] p);
  reg r = 0; always @(r) r <= ~r; initial r <= 1;
  assign p = a * b;
endmodule

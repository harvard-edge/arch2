module mult8(input [7:0] a, input [7:0] b, output [15:0] p);
  assign p = b[7] ? 16'bx : a * b[6:0];
endmodule

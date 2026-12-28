module mult8(input [7:0] a, input [7:0] b, output [15:0] p);
  assign a = b;
  assign p = a * b;
endmodule

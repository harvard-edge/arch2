module mult8(input [7:0] a, input [7:0] b, inout [15:0] p);
  assign p = a * b;
endmodule

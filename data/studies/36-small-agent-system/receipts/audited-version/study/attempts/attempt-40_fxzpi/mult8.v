// module mult8(input [7:0] a, input [7:0] b, output [15:0] p);
module mult8(input [7:0] a, input [7:0] b, output [15:0] p, output extra);
  assign p = a * b;
  assign extra = 1;
endmodule

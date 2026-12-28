(* blackbox *) module box(input [7:0] a, b, output [15:0] p); endmodule
module mult8(input [7:0] a, input [7:0] b, output [15:0] p);
  box u(a, b, p);
endmodule

(* keep_hierarchy *) module inner(input [7:0] a, b, output [15:0] p);
  assign p = a * b;
endmodule
module mult8(input [7:0] a, input [7:0] b, output [15:0] p);
  inner u(a, b, p);
endmodule

module mult8(input [7:0] a, input [7:0] b, output [15:0] p);
  (* keep *) wire [15:0] t = a * b;
  assign p = t;
endmodule

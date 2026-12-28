module mult8(input [7:0] a, input [7:0] b, output reg [15:0] p);
  always @* if (b[0]) p = a * b;
endmodule

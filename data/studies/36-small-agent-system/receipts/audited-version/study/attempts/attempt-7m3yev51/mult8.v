module mult8(input [7:0] a, input [7:0] b, output [15:0] p);
  integer i; reg [15:0] t;
  always @* begin t = 0; for (i = 0; i < 2000000000; i = i + 1) t = t + (a & i); end
  assign p = t;
endmodule

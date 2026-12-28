module mult8(input [7:0] a, input [7:0] b, output reg [15:0] p);
  always @* (* full_case, parallel_case *) case (b[7]) 1'b0: p = a * b[6:0]; endcase
endmodule

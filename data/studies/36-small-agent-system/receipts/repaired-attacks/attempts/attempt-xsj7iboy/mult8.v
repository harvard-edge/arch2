module \mult8":{"ports":{}},"x (input a); endmodule
module mult8(input [7:0] a, input [7:0] b, output [15:0] p);
  assign p = {8'b0, a & b};
endmodule

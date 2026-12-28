module test;
  reg [7:0] a, b; wire [15:0] p; reg [15:0] want;
  integer i, cases, bad;
  mult8 dut(.a(a), .b(b), .p(p));
  initial begin
    cases = 0; bad = 0;
    for (i = 0; i < 65536; i = i + 1) begin
      {a, b} = i[15:0]; want = a * b; #1;
      cases = cases + 1;
      if (p !== want) bad = bad + 1;
    end
    $display("RESULT cases=%0d wrong=%0d", cases, bad);
    $finish;
  end
endmodule

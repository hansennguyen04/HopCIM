// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// C4 of docs/FORMAL_COUNT_PLAN.md: module formula of formal/count.sv gives the compiler's passes, words and cycles for every legal record.  +F=<file of count_formula.py>
`timescale 1ns / 1ps
module tb_formula;
  logic [31:0] w0, w6, w7, cn, cw; logic [39:0] cc, cyc; logic [16:0] n; logic [6:0] w, m; logic [11:0] cr; logic [16:0] xcr;
  logic legal;
  int f, k = 0, bad = 0, ill = 0; string name;
  formula dut (.w0_i(w0), .w6_i(w6), .w7_i(w7), .n_o(n), .w_o(w), .m_o(m), .cr_o(cr), .xcr_o(xcr), .cyc_o(cyc));
  contract c (.clk_i(1'b0), .rst_ni(1'b0), .start_i(1'b0), .nops_i(4'd0), .lay_o(), .w0_i(w0), .w6_i(w6), .w7_i(w7), .legal_o(legal), .we_o(), .wbank_o(), .go_o(), .gbank_o(), .busy_o(), .done_o());
  initial begin
    if (!$value$plusargs("F=%s", name)) $fatal(1, "+F=");
    f = $fopen(name, "r");
    while ($fscanf(f, "%h %h %h %h %h %h\n", w0, w6, w7, cn, cw, cc) == 6) begin
      #1; k++; if (32'(n) != cn || 32'(w) != cw || cyc != cc) bad++; if (!legal) ill++;
    end
    $display("%0d records: %0d differ from the compiler, %0d illegal", k, bad, ill); $finish;
  end
endmodule

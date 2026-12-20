// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// R5 of docs/FORMAL_NET2_PLAN.md: module formula_all of formal/count_all.sv gives the compiler's passes, words and cycles for every legal record.  +F=<file of net2_formula.py or count_formula.py>; +COUNT: how many older shapes the checker accepts
`timescale 1ns / 1ps
module tb_formula_all;
  logic [31:0] w0, w6, w7, cn, cw; logic [39:0] cc, cyc; logic [16:0] n; logic [6:0] w, m; logic [11:0] cr; logic [16:0] xcr;
  logic legal, waits;
  int f, k = 0, bad = 0, ill = 0; string name;
  formula_all dut (.waits_o(waits), .fc_o(), .R_o(), .C_o(), .ow_o(), .oh_o(), .w0_i(w0), .w6_i(w6), .w7_i(w7), .n_o(n), .w_o(w), .m_o(m), .cr_o(cr), .xcr_o(xcr), .cyc_o(cyc));
  contract_all c (.clk_i(1'b0), .rst_ni(1'b0), .start_i(1'b0), .nops_i(4'd0), .lay_o(), .w0_i(w0), .w6_i(w6), .w7_i(w7), .legal_o(legal), .we_o(), .wbank_o(), .go_o(), .gbank_o(), .busy_o(), .done_o());
  initial begin
    if ($test$plusargs("COUNT")) begin                                     // how many older records the checker accepts, over every value of the fields that matter
      w6 = 0; w7 = 0; cn = 0;
      for (int i = 0; i < 1 << 13; i++) begin w0 = {6'd0, i[12:10], i[9:6], 6'd15, 5'd0, i[5:4], i[3:2], i[1:0], 2'd0}; #1; cn += 32'(legal); end      // convolution: C, R, map, channels in, stride, size
      for (int i = 0; i < 1 << 8; i++)  begin w0 = {13'd0, i[7:2], 5'd0, i[1:0], 6'd1}; #1; k += int'(legal); end                                       // addition: channels, map
      $display("the checker accepts %0d older convolutions and %0d additions", cn, k); $finish;
    end
    if (!$value$plusargs("F=%s", name)) $fatal(1, "+F=");
    f = $fopen(name, "r");
    while ($fscanf(f, "%h %h %h %h %h %h\n", w0, w6, w7, cn, cw, cc) == 6) begin
      #1; k++; if ((!waits && (32'(n) != cn || 32'(w) != cw)) || cyc != cc) bad++; if (!legal) ill++;
    end
    $display("%0d records: %0d differ from the compiler, %0d illegal", k, bad, ill); $finish;
  end
endmodule

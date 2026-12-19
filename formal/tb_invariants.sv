// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// The proof's harness in simulation: every assertion and assumption of formal/gseq_formal.sv is checked in every cycle while the programs of a sweep world run.
// Not a gate; it finds a wrong helper invariant faster than a solver does.   +W=<world directory> [+MAX=<programs>]
`timescale 1ns / 1ps
module tb_invariants;
  logic clk = 0, start = 0, dsc_we = 0;
  always #5 clk = ~clk;
  logic [3:0] nops = 0;
  logic [6:0] dsc_addr = 0;
  logic [31:0] dsc_data = 0, size [7], desc [16384 * 8], cases [16384 * 6];
  int rec, runs = 0, most;
  string d;
  longint unsigned cyc = 0;
  always @(posedge clk) cyc <= cyc + 1;
  gseq_formal f (.clk, .start, .dsc_we, .prm_we(1'b0), .img_we(1'b0), .dbg_re(1'b0), .act_we(1'b0), .w_we(1'b0), .nops, .logit_addr('0), .dsc_addr, .dsc_data, .prm_data('0),
      .act_wdata('0), .w_data('0), .prm_addr('0), .prm_field('0), .w_word('0), .img_addr('0), .img_data('0), .dbg_addr('0), .w_tile('0), .w_row('0));
  task automatic tick(); @(posedge clk); #1; endtask
  initial begin
    if (!$value$plusargs("W=%s", d)) $fatal(1, "+W=");
    if (!$value$plusargs("MAX=%d", most)) most = 1 << 30;
    $readmemh({d, "/size.hex"}, size); $readmemh({d, "/desc.hex"}, desc, 0, int'(size[3]) * 8 - 1); $readmemh({d, "/cases.hex"}, cases, 0, int'(size[4]) * 6 - 1);
    repeat (4) tick();
    for (int k = 0; k < int'(size[4]) && k < most; k++) begin
      rec = int'(cases[k * 6 + 1]); nops <= 4'(cases[k * 6]); dsc_we <= 1;
      for (int w = 0; w < int'(cases[k * 6]) * 8; w++) begin dsc_addr <= 7'(w); dsc_data <= desc[rec * 8 + w]; tick(); end
      dsc_we <= 0; start <= 1; tick(); start <= 0; #1;
      while (f.busy) tick();
      runs++;
    end
    $display("%0d programs, %0d cycles, no assertion failed", runs, cyc); $finish;
  end
endmodule

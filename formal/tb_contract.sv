// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// F3 and the first half of F5 (docs/FORMAL_PLAN.md): the contract machine alone, without the sequencer, on the programs of a sweep world.
//   +W=<world directory> +CYC=<file>    writes "case, layers run, cycles from start to busy low", the format of tb/indep/tb_gseq_x.sv
`timescale 1ns / 1ps
module tb_contract;
  logic clk = 0, rst_n = 0, start = 0, legal, we, go, busy, done;
  always #5 clk = ~clk;
  logic [3:0] nops = 0, lay;
  logic [31:0] size [7], desc [16384 * 8], cases [16384 * 6];
  int rec = 0, f, illegal = 0, runs = 0, nodone = 0;
  longint unsigned cyc = 0, t0;
  string d, cf;
  always @(posedge clk) cyc <= cyc + 1;
  contract c (.clk_i(clk), .rst_ni(rst_n), .start_i(start), .nops_i(nops), .lay_o(lay), .w0_i(desc[(rec + int'(lay)) * 8]), .w6_i(desc[(rec + int'(lay)) * 8 + 6]),
      .w7_i(desc[(rec + int'(lay)) * 8 + 7]), .legal_o(legal), .we_o(we), .wbank_o(), .go_o(go), .gbank_o(), .busy_o(busy), .done_o(done));
  task automatic tick(); @(posedge clk); #1; endtask
  initial begin
    if (!$value$plusargs("W=%s", d) || !$value$plusargs("CYC=%s", cf)) $fatal(1, "+W= +CYC=");
    f = $fopen(cf, "w");
    $readmemh({d, "/size.hex"}, size); $readmemh({d, "/desc.hex"}, desc, 0, int'(size[3]) * 8 - 1); $readmemh({d, "/cases.hex"}, cases, 0, int'(size[4]) * 6 - 1);
    repeat (4) tick(); rst_n = 1; tick();
    for (int k = 0; k < int'(size[4]); k++) for (int n = 1; n <= int'(cases[k * 6]); n++) begin
      rec = int'(cases[k * 6 + 1]); nops = 4'(n); start = 1; t0 = cyc; tick(); start = 0;
      while (busy) begin if (!legal) illegal++; tick(); if (cyc - t0 > 5000000) $fatal(1, "hung"); end
      if (!done) nodone++;
      $fdisplay(f, "%0d %0d %0d", k, n, cyc - t0); runs++;
    end
    $fclose(f); $display("%0d runs, %0d cycles with an illegal record, %0d without done", runs, illegal, nodone); $finish;
  end
endmodule

// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// Step 7 of docs/INDEP_GATES.md (reported, not a gate): the contract machine beside any gseq_x in tb/indep/tb_gseq_x.sv, compared in every cycle. Never part of the kit.
module contract_monitor (input logic clk, rst_n, start, dsc_we, xw_we, go, busy, input logic [3:0] nops, input logic [6:0] dsc_addr, input logic [31:0] wdata);
  logic [31:0] rec [128];
  logic [3:0] lay;
  logic we, pass, run;
  longint unsigned cycles = 0, d_we = 0, d_go = 0, d_busy = 0;
  always @(posedge clk) if (dsc_we) rec[dsc_addr] <= wdata;
  contract c (.clk_i(clk), .rst_ni(rst_n), .start_i(start), .nops_i(nops), .lay_o(lay), .w0_i(rec[{lay, 3'd0}]), .w6_i(rec[{lay, 3'd6}]), .w7_i(rec[{lay, 3'd7}]), .legal_o(),
      .we_o(we), .wbank_o(), .go_o(pass), .gbank_o(), .busy_o(run), .done_o());
  always @(posedge clk) if (rst_n && (run || busy)) begin
    cycles++;
    if (we != xw_we) d_we++;
    if (pass != go) d_go++;
    if (run != busy) d_busy++;
  end
  final $display("contract: %0d cycles of runs; write differs in %0d, pass start in %0d, busy in %0d", cycles, d_we, d_go, d_busy);
endmodule
bind tb_gseq_x contract_monitor i_monitor (.*);

// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// The two models of docs/FORMAL_COUNT_PLAN.md. count_top: the contract machine alone with free records (C1, C2, C5, C6). count_rtl: the same checker in the model of
// formal/gseq_formal.sv, beside the unmodified cim_gseq.sv and cim_engine.sv (C3). The assumptions are E1 to E5 of docs/FORMAL_PLAN.md in both.
`define COUNT_PORTS(X) .busy(X.busy_o), .done(X.done_o), .nops(X.nops), .lay(X.lay_o), .w0(X.w0_i), .w6(X.w6_i), .w7(X.w7_i), .legal(X.legal_o), .we(X.we_o), .go(X.go_o), \
    .w_on(X.w_on), .w_bank(X.w_bank), .i_bank(X.i_bank), .v_end(X.v_end), .last_go(X.last_go), .used(X.used), .full(X.full), .cool0(X.cool[0]), .cool1(X.cool[1]), .gap(X.gap), \
    .lead(X.lead), .low(X.low), .w_oy(X.w_oy), .w_ox(X.w_ox), .w_c(X.w_c), .w_r(X.w_r), .w_k(X.w_k), .words(X.words)

`ifndef RTL
module count_top (
    input logic        clk, start, dsc_we,
    input logic [3:0]  nops, dsc_op,
    input logic [1:0]  dsc_word,                         // 0, 1, 2: record words 0, 6, 7
    input logic [31:0] dsc_data);
  logic rst_n = 1'b0;                                    // E1: reset in the first cycle, not afterwards
  always_ff @(posedge clk) rst_n <= 1'b1;
  logic [31:0] r0 [16], r6 [16], r7 [16];                // the records: free at first, written while idle
  always_ff @(posedge clk) if (dsc_we) case (dsc_word) 2'd0: r0[dsc_op] <= dsc_data; 2'd1: r6[dsc_op] <= dsc_data; 2'd2: r7[dsc_op] <= dsc_data; default: ; endcase
  logic [3:0] lay;
  logic legal, we, go, busy, done;
  contract c (.clk_i(clk), .rst_ni(rst_n), .start_i(start), .nops_i(nops), .lay_o(lay), .w0_i(r0[lay]), .w6_i(r6[lay]), .w7_i(r7[lay]), .legal_o(legal), .we_o(we), .wbank_o(),
      .go_o(go), .gbank_o(), .busy_o(busy), .done_o(done));
  always_comb begin
    e2a: assume (!(start && busy));                      // E2
    e2b: assume (!(dsc_we && busy));
    e2c: assume (!start || (nops != 4'd0));
    e3:  assume (!busy || legal);                        // E3 to E5
  end
  count chk (.clk(clk), .rst_n(rst_n), .start(start), `COUNT_PORTS(c));
`ifdef COVER
  // C6: a finished run of two records, two passes or more each, the first paced by the engine, the second by the fetch. Only for finding the trace.
  logic ran = 1'b0;
  always_ff @(posedge clk) if (rst_n) ran <= 1'b1;
  logic fast, slow;
  always_ff @(posedge clk) if (!rst_n) begin fast <= 1'b0; slow <= 1'b0; end else if (c.last_go) begin
    if ((lay == 4'd0) && (chk.n >= 17'd2) && (chk.w <= 7'd8)) fast <= 1'b1;
    if ((lay == 4'd1) && (chk.n >= 17'd2) && (chk.w >= 7'd10)) slow <= 1'b1;
  end
  always_comb begin
    one_start: assume (start == (rst_n && !ran));
    no_write:  assume (!dsc_we);
    c6: cover (rst_n && done && fast && slow && (c.nops == 4'd2));
  end
`endif
endmodule
`else
module count_rtl #(parameter int unsigned TW = 9) (
    input logic        clk, start, dsc_we, prm_we, img_we, dbg_re, act_we, w_we,
    input logic [3:0]  nops, logit_addr,
    input logic [6:0]  dsc_addr,
    input logic [31:0] dsc_data, prm_data, act_wdata, w_data,
    input logic [10:0] prm_addr,
    input logic [1:0]  prm_field, w_word,
    input logic [9:0]  img_addr,
    input logic [23:0] img_data,
    input logic [13:0] dbg_addr,
    input logic [TW-1:0] w_tile,
    input logic [5:0]  w_row);
  gseq_formal #(.TW(TW)) g (.*);
  count chk (.clk(clk), .rst_n(g.rst_n), .start(start), `COUNT_PORTS(g.c));
  always_comb if (g.rst_n) begin
    t_rtl_busy: assert (g.busy == chk.busy);             // the RTL's own ports: what is counted is cim_gseq's busy_o and done_o
    t_rtl_done: assert (g.done == chk.done);
  end
endmodule
`endif

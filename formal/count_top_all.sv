// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// The models of docs/FORMAL_NET2_PLAN.md. count_rtl_all: the checker of count_all.sv in the model of formal/gseq_formal_all.sv, beside the unmodified cim_gseq.sv and
// cim_engine.sv (R1, R2, R3). count_top_all: the contract machine alone with free records (R7's search for a finished run). same_contract: the new contract machine beside the
// frozen one (R4). The assumptions are E1 to E9 of the plan.
`define COUNT_PORTS(X) .busy(X.busy_o), .done(X.done_o), .nops(X.nops), .lay(X.lay_o), .w0(X.w0_i), .w6(X.w6_i), .w7(X.w7_i), .legal(X.legal_o), .we(X.we_o), .go(X.go_o), \
    .w_on(X.w_on), .w_bank(X.w_bank), .i_bank(X.i_bank), .v_end(X.v_end), .last_go(X.last_go), .fin(X.fin), .used(X.used), .full(X.full), .cool0(X.cool[0]), .cool1(X.cool[1]), .gap(X.gap), \
    .lead(X.lead), .low(X.low), .w_oy(X.w_oy), .w_ox(X.w_ox), .w_c(X.w_c), .w_r(X.w_r), .w_k(X.w_k), .words(X.words)

`ifdef CONTRACT_ONLY
module count_top_all (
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
  contract_all c (.clk_i(clk), .rst_ni(rst_n), .start_i(start), .nops_i(nops), .lay_o(lay), .w0_i(r0[lay]), .w6_i(r6[lay]), .w7_i(r7[lay]), .legal_o(legal), .we_o(we), .wbank_o(),
      .go_o(go), .gbank_o(), .busy_o(busy), .done_o(done));
  always_comb begin
    e2a: assume (!(start && busy));                      // E2
    e2b: assume (!(dsc_we && busy));
    e2c: assume (!start || (nops != 4'd0));
    e3:  assume (!busy || legal);                        // E3 to E9
  end
  count_all chk (.clk(clk), .rst_n(rst_n), .start(start), `COUNT_PORTS(c));
`ifdef COVER
  // R7: a finished run of two records, first a convolution of ResNet8's mode (two passes or more), then a layer of the dense mode. Only for finding the trace.
  logic ran = 1'b0;
  always_ff @(posedge clk) if (rst_n) ran <= 1'b1;
  logic old, dns;
  always_ff @(posedge clk) if (!rst_n) begin old <= 1'b0; dns <= 1'b0; end else if (c.fin) begin
    if ((lay == 4'd0) && c.older && (chk.n >= 17'd2)) old <= 1'b1;
    if ((lay == 4'd1) && c.dense) dns <= 1'b1;
  end
  always_comb begin
    one_start: assume (start == (rst_n && !ran));
    no_write:  assume (!dsc_we);
    mixed_run: cover (rst_n && done && old && dns && (c.nops == 4'd2));
  end
`endif
endmodule

module same_contract (
    input logic        clk, start, dsc_we,
    input logic [3:0]  nops, dsc_op,
    input logic [1:0]  dsc_word,
    input logic [31:0] dsc_data);
  logic rst_n = 1'b0;
  always_ff @(posedge clk) rst_n <= 1'b1;
  logic [31:0] r0 [16], r6 [16], r7 [16];
  always_ff @(posedge clk) if (dsc_we) case (dsc_word) 2'd0: r0[dsc_op] <= dsc_data; 2'd1: r6[dsc_op] <= dsc_data; 2'd2: r7[dsc_op] <= dsc_data; default: ; endcase
  logic [3:0] lay_a, lay_b;
  logic legal_a, we_a, wb_a, go_a, gb_a, busy_a, done_a, legal_b, we_b, wb_b, go_b, gb_b, busy_b, done_b;
  contract     a (.clk_i(clk), .rst_ni(rst_n), .start_i(start), .nops_i(nops), .lay_o(lay_a), .w0_i(r0[lay_a]), .w6_i(r6[lay_a]), .w7_i(r7[lay_a]), .legal_o(legal_a),
      .we_o(we_a), .wbank_o(wb_a), .go_o(go_a), .gbank_o(gb_a), .busy_o(busy_a), .done_o(done_a));
  contract_all b (.clk_i(clk), .rst_ni(rst_n), .start_i(start), .nops_i(nops), .lay_o(lay_b), .w0_i(r0[lay_b]), .w6_i(r6[lay_b]), .w7_i(r7[lay_b]), .legal_o(legal_b),
      .we_o(we_b), .wbank_o(wb_b), .go_o(go_b), .gbank_o(gb_b), .busy_o(busy_b), .done_o(done_b));
  always_comb begin
    e2b: assume (!(dsc_we && busy_a));
    e3:  assume (!busy_a || legal_a);                    // a dense or general program, as the frozen machine defines it
  end
  always_comb if (rst_n) begin
    r4_out:   assert ((we_a == we_b) && (wb_a == wb_b) && (go_a == go_b) && (gb_a == gb_b) && (busy_a == busy_b) && (done_a == done_b) && (lay_a == lay_b));
    r4_legal: assert (!busy_a || legal_b);                // and the new machine accepts it
    r4_idle:  assert (((a.busy_o && (a.low == 6'd0)) || ((a.full == 2'b00) && !a.w_on)) && (a.busy_o || (a.low == 6'd0)) && ((a.lead == 6'd0) || (a.full == 2'b00)));
    r4_state: assert ((a.nops == b.nops) && (14'(a.lead) == b.lead) && (14'(a.low) == b.low) && (a.w_on == b.w_on) && (a.used == b.used) && (a.full == b.full) && (a.cool[0] == b.cool[0]) &&
                      (a.cool[1] == b.cool[1]) && (a.gap == b.gap) && ({a.w_oy, a.w_ox, a.w_c, a.w_r, a.w_k} == {b.w_oy, b.w_ox, b.w_c, b.w_r, b.w_k}));
  end
endmodule
`endif

`ifdef RTL
`ifndef EVERY_CYCLE
`ifdef SIM                                              // formal/tb_all.sv: look once per cycle, just before the clock edge
`define EVERY_CYCLE always @(posedge clk)
`else
`define EVERY_CYCLE always_comb
`endif
`endif
module count_rtl_all #(parameter int unsigned TW = 9) (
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
  gseq_formal_all #(.TW(TW)) g (.*);
  count_all chk (.clk(clk), .rst_n(g.rst_n), .start(start), `COUNT_PORTS(g.c));
  `EVERY_CYCLE if (g.rst_n) begin
    t_rtl_busy: assert (g.busy == chk.busy);             // the RTL's own ports: what is counted is cim_gseq's busy_o and done_o
    t_rtl_done: assert (g.done == chk.done);
  end
endmodule
`endif

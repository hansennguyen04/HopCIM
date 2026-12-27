// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// The model of docs/FORMAL_SEQ_PLAN.md (Q1, Q2, Q3): the unmodified rtl/cim_seq.sv in its default build beside the unmodified rtl/cim_engine.sv, with the theorems of seq_check.sv.
// Assumptions: the reset in the first cycle (no assume needed: rst_n below) and net_rdy_i = 1 (the power domains are on, as in every build without them). Every other input is free.
// With INV: the helper statements that make the theorems inductive. Every one is asserted, none is assumed. They say what each register of the RTL holds in each state of the contract.
`ifndef EVERY_CYCLE
`ifdef SIM
`define EVERY_CYCLE always @(posedge clk)
`else
`define EVERY_CYCLE always_comb
`endif
`endif
`define SEQ_IN(D) .tbase_i(D.tbase[TW-1:0]), .frow_i(D.frow), .zin0_i(D.zin0), .zact_i(D.zact), .zfc_i(D.zfc), .ap_i(1'b0), .ap_g_i('0), .bmax_i(D.bmax), .lraw_i(D.lraw), .feat_we_i(D.feat_we), \
    .feat_addr_i(D.feat_addr), .feat_data_i(D.data), .prm_we_i(D.prm_we), .prm_addr_i(D.prm_addr), .prm_field_i(D.prm_field), .prm_data_i(D.data), .dws_we_i(1'b0) /* NOR: no store program in the proof, as for the weights */, .dws_word_i(D.dws_word), \
    .dws_half_i(D.dws_half), .dws_data_i(D.data), .act_re_i(D.act_re), .act_buf_i(D.act_buf), .act_pos_i(D.act_pos), .act_ch_i(D.act_ch), .logit_addr_i(D.logit_addr)
package seq_formal_pkg;
  typedef struct packed {                              // everything the hardware is fed except the run's settings
    logic [8:0] tbase, w_tile; logic [5:0] frow; logic [7:0] zin0, zact, zfc; logic [15:0] bmax; logic [31:0] lraw, data;
    logic feat_we, prm_we, dws_we, dws_half, act_re, act_buf, w_we; logic [7:0] feat_addr; logic [9:0] prm_addr; logic [1:0] prm_field, w_word; logic [8:0] dws_word;
    logic [6:0] act_pos; logic [5:0] act_ch, w_row; logic [3:0] logit_addr;
  } data_t;
endpackage
module seq_formal import contract_seq_pkg::*, seq_formal_pkg::*; #(parameter int TW = 7) (
    input logic       clk, start, wp, wp_only, wp_frame, wp_reset,
    input logic [3:0] stop,
    input data_t      d);
  logic rst_n = 1'b0;                                  // reset in the first cycle, not afterwards
  always_ff @(posedge clk) rst_n <= 1'b1;

  logic busy, done, err, all_rows, xw_we, xw_bank, go, xbank, rdy, edone; logic [5:0] xw_row; logic [7:0] xw_mask; logic [23:0] xw_data [8]; logic [TW-1:0] tile; logic [4:0] xbits;
  logic signed [47:0] res [16];
  cim_seq #(.TW(TW), .XB(24), .RQ_SG(1'b1), .RQ_2L(1'b1), .NO_L8A(1'b1), .FUSE1(1'b0), .DWU(4), .AP(1'b0)) dut (.clk_i(clk), .rst_ni(rst_n), .rst_seq_ni(rst_n), .rst_dwu_ni(rst_n), .dws_er_i(1'b0), .dws_clr_i(1'b0), .dws_rdy_o(), .dws_verr_o(), .dws_cnt_o(), .start_i(start),
      .stop_i(stop), .wp_i(wp), .wp_only_i(wp_only), .wp_frame_i(wp_frame), .wp_reset_i(wp_reset), .net_rdy_i(1'b1), `SEQ_IN(d), .busy_o(busy), .done_o(done), .err_o(err), .wp_all_o(all_rows),
      .layer_o(), .class_o(), .ap_skip_o(), .net_req_o(), .lmx_o(), .wmax_o(), .bmax_take_o(), .lraw_rd_o(), .lraw_addr_o(), .feat_rdata_o(), .act_rdata_o(), .logit_o(),
      .xw_we_o(xw_we), .xw_bank_o(xw_bank), .xw_row_o(xw_row), .xw_mask_o(xw_mask), .xw_data_o(xw_data), .go_o(go), .tile_o(tile), .xbank_o(xbank), .xbits_o(xbits), .eng_ready_i(rdy),
      .eng_done_i(edone), .res_i(res));
  // NOR branch: the array starts with any contents (rtl/nor_flash.sv under NOR_FORMAL, the weights resident); no program or erase in
  // the proof (w_we and the erase inputs tied low: docs/nor/NOR_GATES.md 3.6)
  cim_engine #(.TILES(1 << TW), .XB(24)) eng (.clk_i(clk), .rst_ni(rst_n), .w_we_i(1'b0), .w_tile_i(d.w_tile[TW-1:0]), .w_row_i(d.w_row), .w_word_i(d.w_word), .w_data_i(d.data), .w_rdy_o(), .nor_er_i(1'b0), .nor_er_all_i(1'b0), .nor_er_tile_i('0), .nor_clr_i(1'b0), .nor_verr_o(), .nor_cnt_o(),
      .x_we_i(1'b0), .x_idx_i('0),
      .x_data_i('0), .xw_we_i(xw_we), .xw_bank_i(xw_bank), .xw_row_i(xw_row), .xw_mask_i(xw_mask), .xw_data_i(xw_data), .start_i(go), .tile_i(tile), .xbits_i(xbits), .accum_i(1'b0),
      .xbank_i(xbank), .ready_o(rdy), .done_o(edone), .busy_o(), .res_o(res));
  // NOR version 2: the store holds (72,64) SECDED code words; the probe reads the decoded word, which is what the unit receives
  // (docs/nor/NOR2_GATES.md, V7)
  logic [63:0] st_dec;
  /* verilator lint_off PINCONNECTEMPTY */
  nor_secded_dec #(.K(64)) i_st_dec (.cw_i(dut.g_dwu.i_dws.g_arr[0].i_arr.mem[dut.g_dwu.dl_word]), .d_o(st_dec), .ce_o(), .ue_o());
  /* verilator lint_on PINCONNECTEMPTY */
`define SEQ_SIGNALS(X) .lg_done(X.lg_done), .chg(X.lmx_chg), .issue(X.issue), .du(X.du), .i_b(X.i_b), .g1_b(X.g1_b), .g_req(X.g_req), .g1_k(X.g1_k), .g1_g(X.g1_g), .g_g(X.g_g), \
    .g_p(X.g_p), .dwu_done(X.dwu_done), .t_g(X.t_pop.cg0), .t_p(X.t_pop.p), .c_v(X.g_dwu.c_v), .dl_v(X.g_dwu.dl_v), .wv_q(X.g_dwu.wv_q), .gb_q(X.g_dwu.gb_q), .wk_q(X.g_dwu.wk_q), .dl_word(X.g_dwu.dl_word), \
    .st_q(st_dec[55:0]), .wsel(X.g_dwu.wsel), .cx(X.g_dwu.cx), .dwu_res(X.dwu_res), .eng_done(X.eng_done_i), .q0_v(X.q0_v), .r0_v(X.r0_v)
  seq_check chk (.clk, .rst_n, .start, .wp, .wp_only, .wp_frame, .stop, .busy, .done, .err, .all_rows, .xw_we, .xw_bank, .xw_row, .go, .xbank, `SEQ_SIGNALS(dut));

`ifdef INV
  // ------------------------------------------------------------------ the contract's state and what it implies
  state_t c, c1, v1, v2;                               // now; in the next cycle; the next vector and the one after it
  word_t  w, w1, w2;                                   // the word arriving now, in 1, in 2 cycles
  logic   N, hd, body, tail, u, f, e, one, two;        // network; stage; unit, final, other engine layer; vector v1 exists; v2 exists
  logic [6:0] lp;                                      // the vector's last pass
  logic [28:1] gv;
  logic [4:0]  gn [29];                                // results of the pass started a cycles ago
  assign c = chk.c; assign w = chk.w; assign gv = chk.gv;
  assign c1 = step(c, 1'b0); assign w1 = word(c1); assign w2 = word(step(c1, 1'b0));
  assign v1 = nextv(c); assign v2 = nextv(v1);
  assign N = (c.part == NET); assign hd = N && (c.st == HD); assign body = N && (c.st == BODY); assign tail = N && (c.st == TAIL);
  assign u = unit(c); assign f = N && final_l(c); assign e = N && !u && !f;
  assign one = !lastv(c); assign two = one && !lastv(v1);
  assign lp = e ? 7'd27 : 7'd0;
  always_ff @(posedge clk) begin gn[0] <= '0; gn[1] <= u ? ((c.g == 4'd9) ? 5'd1 : 5'd7) : f ? 5'd12 : 5'd16; for (int a = 2; a < 29; a++) gn[a] <= gn[a-1]; end
  function automatic logic was(input state_t s, input int a);         // by the contract: did a pass start a cycles ago in this layer or row?
    was = 1'b0;
    if (s.part == ROW) return (int'(s.n) == 44 + a) || (int'(s.n) == 58 + a);
    if ((s.part == NET) && (s.st != HD)) for (int m = 0; m < 4; m++) begin
      if (final_l(s)) was |= (m == 0) && (int'(s.c) == a);
      else if (unit(s)) was |= (int'(s.c) + 9 * m == a) && ((s.g != 4'd0) || (int'(s.p) >= m));
      else if (s.st == TAIL) was |= (int'(s.c) + 9 * m == a);
      else was |= (int'(s.c) == a + 9 * m) || ((s.p != 7'd0) && (int'(s.c) + 36 == a + 9 * m));
    end
  endfunction
  function automatic logic was_b(input state_t s, input int a);       // and from which bank?
    if (s.part == ROW) return 1'b0;
    if (unit(s)) return s.b ^ ((a >= int'(s.c) + 9) && (a < int'(s.c) + 18)) ^ (a >= int'(s.c) + 27);
    return s.b ^ ((s.st == BODY) && (a > int'(s.c)));
  endfunction
  function automatic logic [8:0] store_next(input state_t s, input logic [3:0] g, k);           // the same tap of the next group on the unit
    return (g == 4'd9) ? store(s, 4'd0, k) + 9'd90 : store(s, g, k) + 9'd9;
  endfunction
  function automatic logic [8:0] tag_next(input state_t s, input int k);                         // after the last unit layer: group 0 of the first one
    return ((s.g == 4'd9) && (s.lay == 4'd7)) ? 9'(k) : store_next(s, s.g, 4'(k));
  endfunction
  int   L; int D;                                      // cycles from a pass to its results; length of a pass on the engine
  assign L = u ? 1 : 14; assign D = (c.part == ROW) ? 14 : 9;
  function automatic int half(input logic [4:0] n); return (int'(n) + 1) / 2; endfunction
  logic act [6];                                       // results drain now (0), or drained j cycles ago
  always_comb for (int j = 0; j < 6; j++) begin act[j] = 1'b0; for (int a = 1; a < 29; a++) act[j] |= N && gv[a] && (a > L + j) && (a <= L + half(gn[a]) + j); end
  logic [28:1] ev; assign ev = u ? '0 : gv;             // passes on the engine
  function automatic logic any(input logic [28:1] x, input int lo, hi); any = 1'b0; for (int a = 1; a < 29; a++) any |= x[a] && (a >= lo) && (a <= hi); endfunction

  `EVERY_CYCLE if (rst_n) begin
    // ---- the contract's own states
    k_part: assert (c.part <= NET);
    k_idle: if (c.part == IDLE) assert ({c.only, c.frame, c.stop, c.n, c.rows, c.lay, c.st, c.c, c.g, c.p, c.b} == '0);
    k_head: if (c.part == HEAD) assert ((c.n != '0) && (c.n <= (c.frame ? 7'd110 : 7'd69)) && (c.rows == '0) && (c.lay == '0));
    k_row:  if (c.part == ROW) assert ((c.n <= 7'd93) && (c.rows != '0) && (c.rows <= 6'd49) && (c.lay == '0));
    k_last: if (c.part == LAST) assert ((c.n == '0) && (c.rows == '0) && (c.lay == '0));
    k_net:  if (N) assert ((c.n == '0) && (c.rows == '0) && (c.lay <= 4'd9) && (c.st <= TAIL) && (c.p <= 7'd124) && (c.g <= 4'd9) && (u || (c.g == '0)) && (!f || (c.p == '0)) && (c.b == (c.p[0] ^ c.g[0])));
    k_done: assert (!c.done || (c.part == IDLE));
    k_wpst: if (!N) assert ((c.st == HD) && (c.c == '0) && (c.g == '0) && (c.p == '0) && !c.b);
    k_hd:   if (hd) assert ((c.c >= 7'd1) && (c.c <= words(c) + 7'd1) && (c.g == '0) && (c.p == '0));
    k_body: if (body) assert (c.c <= (f ? 7'd0 : u ? (lastv(c) ? 7'd0 : 7'd8) : (lastv(c) ? 7'd27 : 7'd35)));
    k_tail: if (tail) assert ((c.c >= 7'd1) && (c.c <= (u ? 7'd8 : f ? 7'd26 : 7'd28)) && lastv(c));
    k_stop: if (N) assert ((c.stop == '0) || (c.lay < c.stop));

    // ---- run control
    r_run:  assert ((dut.run == (c.part != IDLE)) && (dut.net_on == N) && (dut.wp_on == ((c.part == HEAD) || (c.part == ROW) || (c.part == LAST))) && !dut.net_wait && !dut.ap_q);
    r_set:  if (dut.run) assert ((dut.stop_q == c.stop) && (dut.lay == c.lay));
    r_wp:   if (dut.wp_on) assert ((dut.wp_only_q == c.only) && (dut.wp_frame_q == c.frame));
    r_time: if (dut.run) assert ((chk.q_stop == c.stop) && (!dut.wp_on || (chk.q_wp && (chk.q_only == c.only) && (chk.q_frame == c.frame))) && !(N && chk.q_wp && chk.q_only));

    // ---- window path
    w_ws:   assert (dut.ws == ((c.part == HEAD) ? ((c.n >= 7'd70) ? 4'd1 : (c.n == 7'd69) ? 4'd2 : (c.n >= 7'd19) ? 4'd3 : 4'd4) :
                               (c.part == ROW) ? ((c.n <= 7'd43) ? 4'd5 : (c.n <= 7'd58) ? 4'd6 : (c.n <= 7'd78) ? 4'd7 : (c.n <= 7'd90) ? 4'd8 : 4'd9) : (c.part == LAST) ? 4'd10 : 4'd0));
    w_n1:   if (c.part == HEAD) assert ((c.n >= 7'd70) ? (dut.w_n == 7'd110 - c.n) : (c.n == 7'd69) ? 1'b1 : (c.n >= 7'd19) ? (dut.w_n == 7'd68 - c.n) : (dut.w_n == ((c.n == 7'd18) ? 7'd0 : 7'd1)));
    w_n2:   if (c.part == ROW) assert ((c.n <= 7'd43) ? (dut.w_n == c.n) : (c.n <= 7'd58) ? (dut.w_n == ((c.n == 7'd44) ? 7'd0 : 7'd1)) : (c.n <= 7'd78) ? 1'b1 :
                                       (c.n <= 7'd90) ? (dut.w_n == c.n - 7'd79) : (dut.w_n == c.n - 7'd91));
    w_lg:   assert ((dut.i_log2.step == (((c.part == HEAD) && (c.n >= 7'd2) && (c.n <= 7'd17)) ? 5'(7'd18 - c.n) : 5'd0)) && (dut.lg_done == ((c.part == HEAD) && (c.n == 7'd1))));
    w_row:  if (c.part == ROW) assert (c.rows == dut.w_last - dut.w_row + 6'd1);
    w_pipe: assert ((dut.la_v == ((c.part == ROW) && (c.n >= 7'd1) && (c.n <= 7'd40))) && (dut.lb_v == ((c.part == ROW) && (c.n >= 7'd2) && (c.n <= 7'd41))) &&
                    (dut.lc_v == ((c.part == ROW) && (c.n >= 7'd3) && (c.n <= 7'd42))) && (dut.ld_v == ((c.part == ROW) && (c.n >= 7'd4) && (c.n <= 7'd43))));
    w_res:  if ((c.part == ROW) && (c.n >= 7'd44)) assert (dut.w_d == 2'(c.n >= 7'd64) + 2'(c.n >= 7'd78));

    // ---- the gather runs two cycles ahead of the words
    g_kind: assert (!dut.g_pw);                                                                   // the fused mode is not built
    g_hd:   if (hd) assert ((c.c <= words(c)) ? (dut.g_on && (7'(dut.g_k) == c.c - 7'd1) && (dut.g_p == '0) && (dut.g_g == '0) && !dut.g_b) :
                                                ((dut.g_on == !f) && (f || ((dut.g_k == '0) && (dut.g_p == 7'd1) && (dut.g_g == '0) && dut.g_b))));
    g_b1:   if (body && (c.c < words(c) - 7'd1)) assert ((dut.g_on == one) && (!one || ((7'(dut.g_k) == c.c + 7'd1) && (dut.g_p == v1.p) && (dut.g_g == v1.g) && (dut.g_b == v1.b))));
    g_b2:   if (body && (c.c >= words(c) - 7'd1)) assert ((dut.g_on == two) && (!two || ((dut.g_k == '0) && (dut.g_p == v2.p) && (dut.g_g == v2.g) && (dut.g_b == v2.b))));
    g_off:  if (!N || tail) assert (!dut.g_on);
    g_req:  assert (dut.g_req == (N && w2.v));
    g_one:  assert (dut.g1_v == (N && w1.v));
    g_w1:   if (dut.g1_v) assert ((dut.g1_last == w1.last) && (dut.g1_b == w1.bank) && (dut.g1_k == w1.k[3:0]) && (!u || ((dut.g1_g == w1.g) && (chk.g1_p == w1.p) && (dut.g1_plast == (w1.p == 7'd124)))));
    g_two:  assert (dut.g2_v == (N && w.v));
    g_w2:   if (dut.g2_v) assert ((dut.g2_last == w.last) && (dut.g2_b == w.bank));
    g_unit: assert ((chk.uq == (w.v && u)) && (!chk.uq || (chk.uq_b == w.bank)));

    g_rows: if (dut.g_on) assert (dut.g_row == row(c, dut.g_k));
    g_rows1: if (dut.g1_v) assert (dut.g1_row == row(c, w1.k));
    g_rows2: if (dut.g2_v) assert (dut.g2_row == row(c, w.k));
    w_rows: if (c.part == ROW) assert ((!dut.la_v || (dut.la_n == 6'(c.n - 7'd1))) && (!dut.lb_v || (dut.lb_n == 6'(c.n - 7'd2))) && (!dut.lc_v || (dut.lc_n == 6'(c.n - 7'd3))) && (!dut.ld_v || (dut.ld_n == 6'(c.n - 7'd4))));
    g_fill: assert ((chk.fill[c.b] == (((c.part == ROW) && (c.n <= 7'd44)) ? ((c.n <= 7'd4) ? 7'd0 : c.n - 7'd4) : (N && !u && hd) ? ((c.c <= 7'd3) ? 7'd0 : c.c - 7'd3) :
                                       (body && !u && (c.c == '0)) ? (words(c) - 7'((c.p == '0))) : 7'd0)) &&
                    (chk.fill[!c.b] == ((body && e && one) ? ((c.c == '0) ? 7'd0 : (c.c <= 7'd11) ? c.c - 7'd1 : 7'd10) : 7'd0)));
    g_left: assert ((chk.left[c.b] == (((c.part == ROW) && (c.n >= 7'd45) && (c.n <= 7'd58)) ? 2'd1 : (body && e && (c.c != '0) && (c.c <= 7'd27)) ? ((c.c <= 7'd9) ? 2'd3 : (c.c <= 7'd18) ? 2'd2 : 2'd1) : 2'd0)) &&
                    (chk.left[!c.b] == 2'd0));

    // ---- banks and the issue of passes
    b_busy: if (N) assert ((dut.bbusy[c.b] == (hd ? (c.c >= 7'd2) : (body && (c.c <= lp)))) && (dut.bbusy[!c.b] == (body && one)));
    b_full: if (N) assert ((dut.bfull[c.b] == (body && e && ((c.c == '0) ? (c.p != '0) : (c.c <= 7'd27)))) && (dut.bfull[!c.b] == (body && e && one && (c.c >= 7'd11))));
    b_cnt:  assert ((dut.bcnt[c.b] == ((body && (c.c > lp) && (c.c < lp + 7'd8)) ? 3'(lp + 7'd8 - c.c) : (tail && (c.c < 7'd8)) ? 3'(7'd8 - c.c) : 3'd0)) && (dut.bcnt[!c.b] == 3'd0));
    b_vec:  if (N && dut.bbusy[c.b]) assert ((dut.vm_last[c.b] == lastv(c)) && (dut.vm_p[c.b] == c.p) && (dut.vm_g[c.b] == c.g));
    b_vec1: if (body && one) assert ((dut.vm_last[!c.b] == lastv(v1)) && (dut.vm_p[!c.b] == v1.p) && (dut.vm_g[!c.b] == v1.g));
    i_on:   assert (dut.i_on == (hd || body));
    i_pass: if (hd || body) assert ((dut.i_b == (c.b ^ (body && (c.c > lp)))) && (dut.i_j == ((e && body && (c.c != '0) && (c.c <= 7'd27)) ? ((c.c <= 7'd9) ? 2'd1 : (c.c <= 7'd18) ? 2'd2 : 2'd3) : 2'd0)));
    i_iss:  assert (dut.issue == (N && contract_seq_pkg::go(c)));
    for (int a = 1; a < 8; a++) /* i_pace */ assert (!(N && gv[a]) || (int'(dut.pace) == ((half(gn[a]) > a) ? half(gn[a]) - a : 0)));
    i_pac0: if (!N || !any(gv, 1, 7)) assert (dut.pace == '0);

    // ---- the history follows the contract
    for (int a = 1; a < 29; a++) begin
      /* h_was */ assert (gv[a] == was(c, a));
      /* h_bank */ assert (!gv[a] || (chk.gb[a] == was_b(c, a)));
      /* h_n */ assert (!(gv[a] && N) || (gn[a] == (e ? 5'd16 : f ? 5'd12 : ((c.g == 4'd9) && (int'(c.p) * 9 + int'(c.c) >= a)) ? 5'd1 : 5'd7)));
    end

    // ---- passes in flight and their results
    q_cnt:  assert (int'(dut.tq_cnt) == (N ? int'(any(gv, 1, u ? 1 : 9)) + int'(!u && any(gv, 10, 14)) : 0));
    q_ptr:  assert (dut.tq_wp == dut.tq_rp + dut.tq_cnt[1:0]);
    for (int a = 1; a < 15; a++) /* q_tag */ if (N && gv[a] && (a <= L)) assert (dut.tq[any(gv, 1, a - 1) ? dut.tq_wp - 2'd2 : dut.tq_wp - 2'd1].n == gn[a]);
    q_vec:  if (u && gv[1]) assert ((dut.tq[dut.tq_rp].p == c.p) && (dut.tq[dut.tq_rp].cg0 == c.g) && (dut.g_dwu.gb_q == c.b));
    q_unit: assert (dut.dwu_done == (u && gv[1]));
    for (int a = 2; a < 29; a++) /* d_rem */ if (N && gv[a] && (a > L) && (a <= L + half(gn[a]))) assert (int'(dut.d_rem) == int'(gn[a]) - 2 * (a - L - 1));
    d_none: if (!act[0]) assert (dut.d_rem == '0);
    q_pipe: assert (((dut.q0_v || dut.r0_v) == act[1]) && ((dut.q1_v || dut.r1_v) == act[2]) && ((dut.q2_v || dut.r2_v) == act[3]) && ((dut.q3_v || dut.r3_v) == act[4]) && ((dut.q4_v || dut.r4_v) == act[5]));

    q_open: assert (int'(chk.open) == (N ? int'(dut.tq_cnt) : (c.part == ROW) ? int'((c.n >= 7'd45) && (c.n <= 7'd63)) + int'((c.n >= 7'd59) && (c.n <= 7'd77)) : 0));
    q_owed: assert (chk.owed == 6'(dut.d_rem) + 6'(dut.q0_v) + 6'(dut.r0_v));

    // ---- the engine's pipeline is the history of its passes
    for (int a = 1; a < 14; a++) /* n_gap */ if (ev[a] && (a < D)) assert (int'(eng.gap) == D - a);
    n_rdy:  if (!any(ev, 1, D - 1)) assert (eng.gap == '0);
    n_iss:  assert (eng.issuing == any(ev, 1, 8));
    // NOR branch: the two new registers keep their reset values (C = 1, and the harness never programs or erases;
    // st 0 = S_IDLE of rtl/nor_flash.sv). Asserted and proved like every helper statement; nothing is assumed.
    n_swait: assert (eng.swait == '0);
    n_dws:   assert (dut.g_dwu.i_dws.st == 3'd0);              // the DW store's flash is idle too (its writes are tied low)
    n_nor:   assert (eng.i_nor.st == 3'd0);
    // NOR version 2: the PIM arrays' write and pending-read registers stay idle (no program in the proof; L = 1).
    // Asserted and proved like every helper statement (docs/nor/NOR2_GATES.md, V7).
    n_arr:   assert (!eng.i_nor.g_arr[0].i_arr.wbusy && !eng.i_nor.g_arr[1].i_arr.wbusy && !eng.i_nor.g_arr[2].i_arr.wbusy && !eng.i_nor.g_arr[3].i_arr.wbusy &&
                     !eng.i_nor.g_arr[0].i_arr.pend && !eng.i_nor.g_arr[1].i_arr.pend && !eng.i_nor.g_arr[2].i_arr.pend && !eng.i_nor.g_arr[3].i_arr.pend);
    n_arrd:  assert (!dut.g_dwu.i_dws.g_arr[0].i_arr.wbusy && !dut.g_dwu.i_dws.g_arr[0].i_arr.pend);
    n_v:    assert ((eng.v1 == any(ev, 2, 9)) && (eng.v2 == any(ev, 3, 10)) && (eng.v3 == any(ev, 4, 11)) && (eng.v4 == any(ev, 5, 12)));
    for (int a = 1; a < 9; a++) /* n_grp */ if (ev[a]) assert ((int'(eng.grp) == a - 1) && (int'(eng.dm8_q) == D - 8));
    n_last: assert (((eng.v1 && eng.m1.last) == ev[9]) && ((eng.v2 && eng.m2.last) == ev[10]) && ((eng.v3 && eng.m3.last) == ev[11]) && ((eng.v4 && eng.m4.last) == ev[12]));
    n_dm:   assert ((!eng.v1 || (int'(eng.m1.dm8) == D - 8)) && (!eng.v2 || (int'(eng.m2.dm8) == D - 8)) && (!eng.v3 || (int'(eng.m3.dm8) == D - 8)) && (!eng.v4 || (int'(eng.m4.dm8) == D - 8)));
    n_pend: assert (eng.pending == any(ev, 13, D + 5));
    for (int a = 13; a < 20; a++) /* n_wait */ if (ev[a] && (a <= D + 5)) assert (int'(eng.wait_cnt) == D + 5 - a);

    // ---- the unit's weights: which store word each register holds
    u_load: assert ((dut.g_dwu.pl_on == (hd && (c.lay == 4'd0) && (c.c <= 7'd9))) && (!dut.g_dwu.pl_on || (7'(dut.g_dwu.pl_k) == c.c - 7'd1)));
    u_wv:   assert (dut.g_dwu.wv_q == ((hd && (c.lay == 4'd0) && (c.c >= 7'd2) && (c.c <= 7'd10)) || (u && body && (((c.p == 7'd123) && (c.c != '0)) || ((c.p == 7'd124) && (c.c == '0))))));
    u_rd:   if (dut.g_dwu.wv_q) assert ((int'(dut.g_dwu.wk_q) == (hd ? int'(c.c) - 2 : (c.c == '0) ? 8 : int'(c.c) - 1)) && (chk.rd_word == (hd ? 9'(dut.g_dwu.wk_q) : tag_next(c, int'(dut.g_dwu.wk_q)))));
    for (int k = 0; k < 9; k++) /* u_tag */ if (N) assert (
        (c.lay == 4'd0) ? ((hd && (int'(c.c) < k + 3)) || (chk.wtag[k] == 9'(k))) :
        !u ? (chk.wtag[k] == ((c.lay >= 4'd8) ? 9'(k) : 9'(45 * int'(c.lay) + k))) :                         // a pointwise layer: the next unit layer's group 0 is there
        (chk.wtag[k] == ((tail || (body && (((c.p == 7'd123) && (int'(c.c) >= k + 2)) || ((c.p == 7'd124) && (int'(c.c) + 7 >= k))))) ? tag_next(c, k) : store(c, c.g, 4'(k)))));
    u_rdat: if (dut.g_dwu.wv_q) assert (dut.g_dwu.st_rd == chk.rd_data);
    for (int k = 0; k < 9; k++) /* u_data */ if (N) assert (((c.lay == 4'd0) && hd && (int'(c.c) < k + 3)) || (dut.g_dwu.wreg[k] == chk.wdata[k]));
    for (int i = 0; i < 7; i++) begin
      /* u_acc0 */ if (u && hd && (c.c >= 7'd3)) assert (dut.g_dwu.acc[0][i] == chk.cur[i]);
      /* u_acc1 */ if (u && (body || (tail && (c.c == 7'd1)))) assert (dut.g_dwu.acc[c.b][i] == chk.full[i]);
      /* u_acc2 */ if (u && body && one && (c.c != '0)) assert (dut.g_dwu.acc[!c.b][i] == chk.cur[i]);
    end
    u_used: if (chk.uq) assert (chk.uq_w == store(c, w.g, w.k[3:0]));
    u_sum0: if (u && hd && (c.c >= 7'd3)) assert (chk.sums[0] == {4'd0, 7'd0, 4'(c.c - 7'd2)});
    u_sum1: if (u && (body || (tail && (c.c == 7'd1)))) assert (chk.sums[c.b] == {c.g, c.p, 4'd9});
    u_sum2: if (u && body && one && (c.c != '0)) assert (chk.sums[!c.b] == {v1.g, v1.p, 4'(c.c)});

    // ---- time
    t_head: if (c.part == HEAD) assert (chk.t == 18'd1 + (c.frame ? 18'd110 : 18'd69) - 18'(c.n));
    t_row:  if (c.part == ROW) assert ((chk.t == 18'd70 + (c.frame ? 18'd41 : 18'd0) + 18'd94 * (18'(all_rows ? 6'd49 : 6'(c.frame)) - 18'(c.rows)) + 18'(c.n)) && (c.rows <= (all_rows ? 6'd49 : 6'(c.frame))));
    t_last: if (c.part == LAST) assert (chk.t == chk.wpc);
    t_net:  if (N) assert (chk.t == chk.wpc + chk.bef[c.lay] + (hd ? 18'(c.c) : f ? 18'd66 + 18'(c.c) : (u ? 18'd11 + 18'd9 * (18'd125 * 18'(c.g) + 18'(c.p)) : 18'd12 + 18'd36 * 18'(c.p)) +
                                                                (tail && e ? 18'd27 : 18'd0) + 18'(c.c)));
  end
`endif
`ifdef SIM
  // NOR branch: the simulation's counterpart of the proofs' arbitrary resident contents (NOR_FORMAL). The flashes' writes are tied
  // low here, so they would hold their start state (version 1: all -1; version 2: 0); instead each array is filled once with random words, just after its
  // start, as the original's random weight and store writes did (docs/nor/NOR_RESULTS.md, deviation 15).
  // NOR version 2: 4 arrays of 266-bit pages and one of 72-bit words, filled with arbitrary code words (docs/nor/NOR2_GATES.md, V7)
  for (genvar s = 0; s < 4; s++) begin : g_fill_w
    initial begin #1; for (int w = 0; w < (1 << TW) * 8; w++)
      eng.i_nor.g_arr[s].i_arr.mem[w] = 266'({$urandom, $urandom, $urandom, $urandom, $urandom, $urandom, $urandom, $urandom, $urandom}); end
  end
  initial begin #1; for (int w = 0; w < 512; w++) dut.g_dwu.i_dws.g_arr[0].i_arr.mem[w] = 72'({$urandom, $urandom, $urandom}); end
`endif
endmodule

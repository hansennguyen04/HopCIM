// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// Theorem 3 of docs/FORMAL_SEQ_PLAN.md: the data does not matter. Two copies of the unmodified rtl/cim_seq.sv and rtl/cim_engine.sv with nothing in common but the clock and the reset
// at the beginning: audio, features, weights, parameters, tile numbers, zero points and all earlier runs are free and different. When both start in the same cycle with the same settings, then
// their input writes, pass starts, busy_o, done_o and err_o are equal in every cycle of the run, as long as both give the same answer to "did the loudest sample change?".
// Neither the contract nor a formula is used here, not in the theorem and not in the statements that make it inductive (with INV; every one is asserted, none is assumed).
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

// ------------------------------------------------------------------ one copy, and what holds for it alone: between runs nothing is left in its pipelines
module seq_side import seq_formal_pkg::*; #(parameter int TW = 7) (
    input logic       clk, rst_n, start, wp, wp_only, wp_frame, wp_reset,
    input logic [3:0] stop,
    input data_t      d,
    output logic      busy, done, err, xw_we, xw_bank, go, xbank, unit_go,
    output logic [5:0] xw_row);
  logic rdy, edone; logic [7:0] xw_mask; logic [23:0] xw_data [8]; logic [TW-1:0] tile; logic [4:0] xbits; logic signed [47:0] res [16];
  cim_seq #(.TW(TW), .XB(24), .RQ_SG(1'b1), .RQ_2L(1'b1), .NO_L8A(1'b1), .FUSE1(1'b0), .DWU(4), .AP(1'b0)) dut (.clk_i(clk), .rst_ni(rst_n), .rst_seq_ni(rst_n), .rst_dwu_ni(rst_n), .dws_er_i(1'b0), .dws_clr_i(1'b0), .dws_rdy_o(), .dws_verr_o(), .dws_cnt_o(), .start_i(start),
      .stop_i(stop), .wp_i(wp), .wp_only_i(wp_only), .wp_frame_i(wp_frame), .wp_reset_i(wp_reset), .net_rdy_i(1'b1), `SEQ_IN(d), .busy_o(busy), .done_o(done), .err_o(err), .wp_all_o(),
      .layer_o(), .class_o(), .ap_skip_o(), .net_req_o(), .lmx_o(), .wmax_o(), .bmax_take_o(), .lraw_rd_o(), .lraw_addr_o(), .feat_rdata_o(), .act_rdata_o(), .logit_o(),
      .xw_we_o(xw_we), .xw_bank_o(xw_bank), .xw_row_o(xw_row), .xw_mask_o(xw_mask), .xw_data_o(xw_data), .go_o(go), .tile_o(tile), .xbank_o(xbank), .xbits_o(xbits), .eng_ready_i(rdy),
      .eng_done_i(edone), .res_i(res));
  // NOR branch: the array starts with any contents (rtl/nor_flash.sv under NOR_FORMAL, the weights resident); no program or erase in
  // the proof (w_we and the erase inputs tied low: docs/nor/NOR_GATES.md 3.6)
  cim_engine #(.TILES(1 << TW), .XB(24)) eng (.clk_i(clk), .rst_ni(rst_n), .w_we_i(1'b0), .w_tile_i(d.w_tile[TW-1:0]), .w_row_i(d.w_row), .w_word_i(d.w_word), .w_data_i(d.data), .w_rdy_o(), .nor_er_i(1'b0), .nor_er_all_i(1'b0), .nor_er_tile_i('0), .nor_clr_i(1'b0), .nor_verr_o(), .nor_cnt_o(),
      .x_we_i(1'b0), .x_idx_i('0),
      .x_data_i('0), .xw_we_i(xw_we), .xw_bank_i(xw_bank), .xw_row_i(xw_row), .xw_mask_i(xw_mask), .xw_data_i(xw_data), .start_i(go), .tile_i(tile), .xbits_i(xbits), .accum_i(1'b0),
      .xbank_i(xbank), .ready_o(rdy), .done_o(edone), .busy_o(), .res_o(res));
  assign unit_go = dut.issue && dut.du;

`ifdef INV
  // the passes of the last 28 cycles: on the engine for the network (e), for the window path (w), on the unit (u); results; length on the engine; cycles until its results
  logic [28:1] e, w, u, alive, wait_p; logic [4:0] n [29];
  always_ff @(posedge clk or negedge rst_n) if (!rst_n) begin e <= '0; w <= '0; u <= '0; end else begin e <= {e[27:1], dut.issue && !dut.du}; w <= {w[27:1], dut.wp_go}; u <= {u[27:1], unit_go}; end
  assign n[0] = dut.i_tag.n;
  always_ff @(posedge clk) for (int a = 1; a < 29; a++) n[a] <= n[a-1];
  function automatic int half(input logic [4:0] x); return (int'(x) + 1) / 2; endfunction
  function automatic logic any(input logic [28:1] x, input int lo, hi); any = 1'b0; for (int a = 1; a < 29; a++) any |= x[a] && (a >= lo) && (a <= hi); endfunction
  logic [28:1] act [6];                                // the results of pass a drain now (0), or drained j cycles ago

  always_comb for (int a = 1; a < 29; a++) begin
    for (int j = 0; j < 6; j++) act[j][a] = (e[a] && (a > 14 + j) && (a <= 14 + half(n[a]) + j)) || (u[a] && (a > 1 + j) && (a <= 1 + half(n[a]) + j));
    wait_p[a] = (e[a] || u[a]) && (a < half(n[a]));
    alive[a] = (e[a] && (a <= 19 + half(n[a]))) || (u[a] && (a <= 6 + half(n[a])));
  end
  logic [28:1] x; assign x = e | w;                    // on the engine
  logic NET, ROWS; assign NET = dut.net_on; assign ROWS = (dut.ws == 4'd6) || (dut.ws == 4'd7);

  `EVERY_CYCLE if (rst_n) begin
    i_run:  assert ((dut.run == (dut.net_on || dut.wp_on)) && !(dut.net_on && dut.wp_on) && !dut.net_wait && !dut.ap_q && (dut.wp_on == (dut.ws != 4'd0)) && (dut.ws <= 4'd10) && (dut.lay <= 4'd9));
    i_fuse: assert (!dut.g_pw && (dut.vm_pw == 2'b00));
    for (int a = 1; a < 29; a++) begin
      /* i_one */  assert (!(e[a] && w[a]) && !(e[a] && u[a]) && !(w[a] && u[a]));
      /* i_n */    assert ((!e[a] || (n[a] == 5'd16) || (n[a] == 5'd12)) && (!u[a] || (n[a] == 5'd7) || (n[a] == 5'd1)));
      /* i_far */  assert (!x[a] || !any(x, a - (w[a] ? 13 : 8), a - 1));                                       // passes on the engine are its pass time apart
      /* i_farn */ assert (!(e[a] || u[a]) || !any(e | u, a - half(n[a]) + 1, a - 1));                          // and far enough for the results
      /* i_live */ assert (!alive[a] || (NET && (u[a] == dut.du)));                                             // a pass whose results are on the way belongs to the layer that runs
      /* i_pace */ assert (!(e[a] || u[a]) || (a >= half(n[a])) || (int'(dut.pace) == half(n[a]) - a));
      /* i_rem */  assert (!act[0][a] || (int'(dut.d_rem) == int'(n[a]) - 2 * (a - (u[a] ? 1 : 14) - 1)));
      /* i_gap */  assert (!x[a] || (a >= (w[a] ? 14 : 9)) || (int'(eng.gap) == (w[a] ? 14 : 9) - a));
      /* i_grp */  assert (!x[a] || (a > 8) || ((int'(eng.grp) == a - 1) && (eng.dm8_q == (w[a] ? 5'd6 : 5'd1))));
      /* i_wait */ assert (!x[a] || (a < 13) || (a > (w[a] ? 19 : 14)) || (int'(eng.wait_cnt) == (w[a] ? 19 : 14) - a));
      /* i_dm */   assert ((!x[a] || (a < 2) || (a > 9) || (eng.m1.dm8 == (w[a] ? 5'd6 : 5'd1))) && (!x[a] || (a < 3) || (a > 10) || (eng.m2.dm8 == (w[a] ? 5'd6 : 5'd1))) &&
                           (!x[a] || (a < 4) || (a > 11) || (eng.m3.dm8 == (w[a] ? 5'd6 : 5'd1))) && (!x[a] || (a < 5) || (a > 12) || (eng.m4.dm8 == (w[a] ? 5'd6 : 5'd1))));
      /* i_tag */  if (e[a] && (a <= 14)) assert (dut.tq[dut.tq_rp + 2'(any(e, a + 1, 14))].n == n[a]);
    end
    i_tagu: if (u[1]) assert (dut.tq[dut.tq_rp].n == n[1]);
    i_gap0: if (!any(e, 1, 8) && !any(w, 1, 13)) assert (eng.gap == '0);
    i_eng:  assert ((eng.issuing == any(x, 1, 8)) && (eng.v1 == any(x, 2, 9)) && (eng.v2 == any(x, 3, 10)) && (eng.v3 == any(x, 4, 11)) && (eng.v4 == any(x, 5, 12)) &&
                    (eng.pending == (any(x, 13, 14) || any(w, 15, 19))));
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
    i_last: assert (((eng.v1 && eng.m1.last) == x[9]) && ((eng.v2 && eng.m2.last) == x[10]) && ((eng.v3 && eng.m3.last) == x[11]) && ((eng.v4 && eng.m4.last) == x[12]));
    i_tq:   assert ((int'(dut.tq_cnt) == (u[1] ? 1 : 0) + (any(e, 1, 5) ? 1 : 0) + (any(e, 6, 14) ? 1 : 0)) && (dut.tq_wp == dut.tq_rp + dut.tq_cnt[1:0]));
    i_unit: assert (dut.dwu_done == u[1]);
    i_rem0: if (act[0] == '0) assert (dut.d_rem == '0);
    i_pac0: if (wait_p == '0) assert (dut.pace == '0);
    i_pipe: assert (((dut.q0_v || dut.r0_v) == (act[1] != '0)) && ((dut.q1_v || dut.r1_v) == (act[2] != '0)) && ((dut.q2_v || dut.r2_v) == (act[3] != '0)) &&
                    ((dut.q3_v || dut.r3_v) == (act[4] != '0)) && ((dut.q4_v || dut.r4_v) == (act[5] != '0)));
    for (int b = 0; b < 2; b++) for (int a = 1; a < 8; a++) /* i_bcnt */ assert (!(int'(dut.bcnt[b]) == 8 - a) || e[a] || u[a]);
    // the window path
    i_wrow: for (int a = 1; a < 20; a++) assert (!w[a] || ROWS);
    i_wd:   if (ROWS) assert (int'(dut.w_d) + (any(w, 1, 6) ? 1 : 0) + (any(w, 7, 19) ? 1 : 0) == ((dut.ws == 4'd6) ? int'(dut.w_n) : 2));
    i_wn:   assert (((dut.ws != 4'd5) || (dut.w_n <= 7'd43)) && ((dut.ws != 4'd6) || (dut.w_n <= 7'd1)) && ((dut.ws != 4'd4) || (dut.w_n <= 7'd1)));
    i_wp:   assert ((dut.la_v == ((dut.ws == 4'd5) && (dut.w_n >= 7'd1) && (dut.w_n <= 7'd40))) && (dut.lb_v == ((dut.ws == 4'd5) && (dut.w_n >= 7'd2) && (dut.w_n <= 7'd41))) &&
                    (dut.lc_v == ((dut.ws == 4'd5) && (dut.w_n >= 7'd3) && (dut.w_n <= 7'd42))) && (dut.ld_v == ((dut.ws == 4'd5) && (dut.w_n >= 7'd4))));
    i_log:  assert ((dut.i_log2.step != '0 || dut.lg_done) == ((dut.ws == 4'd4) && (dut.w_n == 7'd1)));
    i_log1: assert (!(dut.lg_done && (dut.i_log2.step != '0)) && (dut.i_log2.step <= 5'd16));
    // the gather: the bank whose passes start next holds the older vector; when the last pass has started, no word is left on its way
    i_quiet: if (!NET || !dut.i_on) assert (!dut.g_on && !dut.g1_v && !dut.g2_v && (!NET || (dut.bbusy == 2'b00)) && (NET || !dut.i_on));
    if (NET) begin
      i_k:    assert (dut.g_k <= dut.g_ncm1);
      i_gk:   if (dut.g_on && (dut.g_k != '0)) assert (dut.bbusy[dut.g_b] && !dut.bfull[dut.g_b] && (dut.vm_last[dut.g_b] == dut.g_lastv) && dut.g1_v);
      i_g1:   if (dut.g1_v) assert (dut.bbusy[dut.g1_b] && !dut.bfull[dut.g1_b] && (dut.g1_last ? (!dut.g_on || ((dut.g_k == '0) && (dut.g_b != dut.g1_b))) : (dut.g_on && (dut.g_k != '0) && (dut.g_b == dut.g1_b))));
      i_g2:   if (dut.g2_v) assert (dut.bbusy[dut.g2_b] && !dut.bfull[dut.g2_b] && (dut.g2_last ? (!dut.g1_v || (dut.g1_b != dut.g2_b)) : (dut.g1_v && (dut.g1_b == dut.g2_b))));
      i_next: if (dut.g_on) assert ((dut.g_b != dut.i_b) == (dut.bbusy[dut.i_b] && (dut.bbusy[!dut.i_b] == (dut.g_k != '0))));
      i_old:  if (dut.bbusy[!dut.i_b]) assert (dut.bbusy[dut.i_b] && !dut.vm_last[dut.i_b] && (dut.bfull[dut.i_b] || (dut.g2_v && dut.g2_last && (dut.g2_b == dut.i_b))));
      for (int b = 0; b < 2; b++) begin
        /* i_lst */  assert (!(dut.bbusy[b] && dut.vm_last[b]) || !dut.g_on || ((dut.g_b == b[0]) && (dut.g_k != '0)));
        /* i_full */ assert (!dut.bfull[b] || dut.bbusy[b]);
        /* i_miss */ assert (!dut.bbusy[b] || dut.bfull[b] || (dut.g_on && (dut.g_k != '0) && (dut.g_b == b[0])) || (dut.g1_v && (dut.g1_b == b[0])) || (dut.g2_v && (dut.g2_b == b[0])));
      end
    end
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

// ------------------------------------------------------------------ the theorem
module seq_pair import seq_formal_pkg::*; #(parameter int TW = 7) (
    input logic       clk,
    input logic       start_a, wp_a, only_a, frame_a, reset_a, start_b, wp_b, only_b, frame_b, reset_b,
    input logic [3:0] stop_a, stop_b,
    input data_t      d_a, d_b);
  logic rst_n = 1'b0;
  always_ff @(posedge clk) rst_n <= 1'b1;
  logic busy_a, done_a, err_a, xw_we_a, xw_bank_a, go_a, xbank_a, unit_a, busy_b, done_b, err_b, xw_we_b, xw_bank_b, go_b, xbank_b, unit_b; logic [5:0] xw_row_a, xw_row_b;
  seq_side #(.TW(TW)) a (.clk, .rst_n, .start(start_a), .wp(wp_a), .wp_only(only_a), .wp_frame(frame_a), .wp_reset(reset_a), .stop(stop_a), .d(d_a), .busy(busy_a), .done(done_a), .err(err_a), .xw_we(xw_we_a),
      .xw_bank(xw_bank_a), .go(go_a), .xbank(xbank_a), .unit_go(unit_a), .xw_row(xw_row_a));
  seq_side #(.TW(TW)) b (.clk, .rst_n, .start(start_b), .wp(wp_b), .wp_only(only_b), .wp_frame(frame_b), .wp_reset(reset_b), .stop(stop_b), .d(d_b), .busy(busy_b), .done(done_b), .err(err_b), .xw_we(xw_we_b),
      .xw_bank(xw_bank_b), .go(go_b), .xbank(xbank_b), .unit_go(unit_b), .xw_row(xw_row_b));

  // same settings: with or without the window path; with it, the same wp_only and wp_frame; the same stop if the network runs. So there are 16 + 4 + 64 = 84 kinds of run, counting the answer
  logic same, together;
  assign same = (wp_a == wp_b) && (!wp_a || ((only_a == only_b) && (frame_a == frame_b))) && ((wp_a && only_a) || (stop_a == stop_b));
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) together <= 1'b0;
    else if (start_a && !busy_a && start_b && !busy_b && same) together <= 1'b1;
    else together <= together && busy_a && !(a.dut.lg_done && (a.dut.lmx_chg != b.dut.lmx_chg));

  `EVERY_CYCLE if (rst_n && together) begin
    e_busy: assert (busy_a == busy_b);
    e_done: assert (done_a == done_b);
    e_err:  assert (err_a == err_b);
    e_write: assert ((xw_we_a == xw_we_b) && (!xw_we_a || ((xw_bank_a == xw_bank_b) && (xw_row_a == xw_row_b))));
    e_pass: assert ((go_a == go_b) && (!go_a || (xbank_a == xbank_b)));
    e_unit: assert (unit_a == unit_b);
`ifdef INV                                             // why: the registers that decide the timing are equal
    s_run:  assert ((a.dut.wp_on == b.dut.wp_on) && (a.dut.net_on == b.dut.net_on) && (a.dut.lay == b.dut.lay) && (a.dut.ws == b.dut.ws));
    s_set:  assert ((!a.dut.wp_on || ((a.dut.wp_only_q == b.dut.wp_only_q) && (a.dut.wp_frame_q == b.dut.wp_frame_q))) && ((a.dut.wp_on && a.dut.wp_only_q) || !busy_a || (a.dut.stop_q == b.dut.stop_q)));
    s_wn:   assert (!a.dut.wp_on || ((a.dut.w_n == b.dut.w_n) || (a.dut.ws == 4'd2)));
    s_wrow: assert ((a.dut.ws < 4'd5) || (a.dut.ws > 4'd9) || (6'(a.dut.w_last - a.dut.w_row) == 6'(b.dut.w_last - b.dut.w_row)));
    s_wd:   assert (!a.ROWS || (a.dut.w_d == b.dut.w_d));
    s_log:  assert ((a.dut.i_log2.step == b.dut.i_log2.step) && (a.dut.lg_done == b.dut.lg_done));
    s_ldn:  assert ((!a.dut.la_v || (a.dut.la_n == b.dut.la_n)) && (!a.dut.lb_v || (a.dut.lb_n == b.dut.lb_n)) && (!a.dut.lc_v || (a.dut.lc_n == b.dut.lc_n)) && (!a.dut.ld_v || (a.dut.ld_n == b.dut.ld_n)));
    s_gat:  if (a.dut.net_on) assert ((a.dut.g_on == b.dut.g_on) && (a.dut.g_b == b.dut.g_b) && (a.dut.g_p == b.dut.g_p) && (a.dut.g_g == b.dut.g_g) && (a.dut.g_k == b.dut.g_k) && (a.dut.g_row == b.dut.g_row));
    s_g1:   assert ((a.dut.g1_v == b.dut.g1_v) && (!a.dut.g1_v || ((a.dut.g1_b == b.dut.g1_b) && (a.dut.g1_last == b.dut.g1_last) && (a.dut.g1_row == b.dut.g1_row))));
    s_g2:   assert ((a.dut.g2_v == b.dut.g2_v) && (!a.dut.g2_v || ((a.dut.g2_b == b.dut.g2_b) && (a.dut.g2_last == b.dut.g2_last) && (a.dut.g2_row == b.dut.g2_row))));
    s_bank: if (a.dut.net_on) assert ((a.dut.bbusy == b.dut.bbusy) && (a.dut.bfull == b.dut.bfull) && (a.dut.bcnt[0] == b.dut.bcnt[0]) && (a.dut.bcnt[1] == b.dut.bcnt[1]));
    for (int k = 0; k < 2; k++) /* s_vec */ if (a.dut.net_on && a.dut.bbusy[k]) assert ((a.dut.vm_last[k] == b.dut.vm_last[k]) && (a.dut.vm_g[k] == b.dut.vm_g[k]));
    s_iss:  if (a.dut.net_on) assert ((a.dut.i_on == b.dut.i_on) && (a.dut.i_b == b.dut.i_b) && (a.dut.i_j == b.dut.i_j));
    s_pace: assert ((a.dut.pace == b.dut.pace) && (a.dut.tq_cnt == b.dut.tq_cnt) && (a.dut.d_rem == b.dut.d_rem) && (a.dut.dwu_done == b.dut.dwu_done));
    for (int k = 0; k < 3; k++) /* s_tag */ if (k < int'(a.dut.tq_cnt)) assert (a.dut.tq[a.dut.tq_rp + 2'(k)].n == b.dut.tq[b.dut.tq_rp + 2'(k)].n);
    s_res:  assert (((a.dut.q0_v || a.dut.r0_v) == (b.dut.q0_v || b.dut.r0_v)) && ((a.dut.q1_v || a.dut.r1_v) == (b.dut.q1_v || b.dut.r1_v)) && ((a.dut.q2_v || a.dut.r2_v) == (b.dut.q2_v || b.dut.r2_v)) &&
                    ((a.dut.q3_v || a.dut.r3_v) == (b.dut.q3_v || b.dut.r3_v)) && ((a.dut.q4_v || a.dut.r4_v) == (b.dut.q4_v || b.dut.r4_v)));
    s_eng:  assert ((a.eng.gap == b.eng.gap) && (a.eng.issuing == b.eng.issuing) && (a.eng.v1 == b.eng.v1) && (a.eng.v2 == b.eng.v2) && (a.eng.v3 == b.eng.v3) && (a.eng.v4 == b.eng.v4) &&
                    (a.eng.pending == b.eng.pending) && (!a.eng.pending || (a.eng.wait_cnt == b.eng.wait_cnt)) && (!a.eng.issuing || ((a.eng.grp == b.eng.grp) && (a.eng.dm8_q == b.eng.dm8_q))));
    s_engm: assert ((!a.eng.v1 || ((a.eng.m1.last == b.eng.m1.last) && (a.eng.m1.dm8 == b.eng.m1.dm8))) && (!a.eng.v2 || ((a.eng.m2.last == b.eng.m2.last) && (a.eng.m2.dm8 == b.eng.m2.dm8))) &&
                    (!a.eng.v3 || ((a.eng.m3.last == b.eng.m3.last) && (a.eng.m3.dm8 == b.eng.m3.dm8))) && (!a.eng.v4 || ((a.eng.m4.last == b.eng.m4.last) && (a.eng.m4.dm8 == b.eng.m4.dm8))));
`endif
  end
endmodule

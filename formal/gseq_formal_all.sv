// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// Theorem 1 of docs/FORMAL_NET2_PLAN.md: rtl/cim_gseq.sv in all its modes beside rtl/cim_engine.sv keeps the contract machine's timing in every cycle.
// gseq_formal.sv (the first proof, dense and general modes) extended by ResNet8's convolutions, final layer, additions and pooling.
// assume: only the surroundings (E1 to E9). assert: the theorem (A1 to A3, S1, S2) and, with INV defined, the helper invariants that make it inductive.
// Every helper invariant is asserted, none is assumed. All inputs that are not named in an assumption are free.
`ifndef EVERY_CYCLE
`ifdef SIM                                              // formal/tb_all.sv: look once per cycle, just before the clock edge
`define EVERY_CYCLE always @(posedge clk)
`else
`define EVERY_CYCLE always_comb
`endif
`endif
module gseq_formal_all #(parameter int unsigned TW = 9) (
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

  logic rst_n = 1'b0;                                  // E1: reset in the first cycle, not afterwards
  always_ff @(posedge clk) rst_n <= 1'b1;

  logic busy, done, err, xw_we, xw_bank, go, accum, xbank, rdy, edone;
  logic [5:0] xw_row;
  logic [7:0] xw_mask;
  logic [23:0] xw_data [8];
  logic [TW-1:0] tile;
  logic [4:0] xbits;
  logic signed [47:0] res [16];
  cim_gseq #(.TW(TW), .XB(24), .DENSE(1'b1), .GCONV(1'b1)) dut (.clk_i(clk), .rst_ni(rst_n), .start_i(start), .nops_i(nops), .busy_o(busy), .done_o(done), .err_o(err),
      .class_o(), .dsc_we_i(dsc_we), .dsc_addr_i(dsc_addr), .dsc_data_i(dsc_data), .prm_we_i(prm_we), .prm_addr_i(prm_addr), .prm_field_i(prm_field), .prm_data_i(prm_data),
      .img_we_i(img_we), .img_addr_i(img_addr), .img_data_i(img_data), .dbg_re_i(dbg_re), .dbg_addr_i(dbg_addr), .dbg_rdata_o(), .act_we_i(act_we), .act_wdata_i(act_wdata),
      .logit_addr_i(logit_addr), .logit_o(), .xw_we_o(xw_we), .xw_bank_o(xw_bank), .xw_row_o(xw_row), .xw_mask_o(xw_mask), .xw_data_o(xw_data), .go_o(go), .tile_o(tile),
      .accum_o(accum), .xbank_o(xbank), .xbits_o(xbits), .eng_ready_i(rdy), .eng_done_i(edone), .res_i(res));
  // NOR branch: the array starts with any contents (rtl/nor_flash.sv under NOR_FORMAL, the weights resident); no program or erase in
  // the proof (w_we and the erase inputs tied low: docs/nor/NOR_GATES.md 3.6)
  // The RTL simulation of R6 (formal/tb_all.sv, built with -DSIM) loads the real weights through w_we, waiting for w_rdy_o;
  // the proofs (no SIM) keep it tied low.
  logic w_we_eng;
`ifdef SIM
  assign w_we_eng = w_we;
`else
  assign w_we_eng = 1'b0;
`endif
  cim_engine #(.TILES(1 << TW), .XB(24)) eng (.clk_i(clk), .rst_ni(rst_n), .w_we_i(w_we_eng), .w_tile_i(w_tile), .w_row_i(w_row), .w_word_i(w_word), .w_data_i(w_data),
      .w_rdy_o(), .nor_er_i(1'b0), .nor_er_all_i(1'b0), .nor_er_tile_i('0), .nor_clr_i(1'b0), .nor_verr_o(), .nor_cnt_o(),
      .x_we_i(1'b0), .x_idx_i('0), .x_data_i('0), .xw_we_i(xw_we), .xw_bank_i(xw_bank), .xw_row_i(xw_row), .xw_mask_i(xw_mask), .xw_data_i(xw_data), .start_i(go), .tile_i(tile),
      .xbits_i(xbits), .accum_i(accum), .xbank_i(xbank), .ready_o(rdy), .done_o(edone), .busy_o(), .res_o(res));

  logic [3:0] lay;
  logic c_legal, c_we, c_wbank, c_go, c_gbank, c_busy, c_done;
  contract_all c (.clk_i(clk), .rst_ni(rst_n), .start_i(start), .nops_i(nops), .lay_o(lay), .w0_i(dut.dsc_m[{lay, 3'd0}]), .w6_i(dut.dsc_m[{lay, 3'd6}]),
      .w7_i(dut.dsc_m[{lay, 3'd7}]), .legal_o(c_legal), .we_o(c_we), .wbank_o(c_wbank), .go_o(c_go), .gbank_o(c_gbank), .busy_o(c_busy), .done_o(c_done));

  // ------------------------------------------------------------------ the surroundings
  `EVERY_CYCLE begin
    e2a: assume (!(start && busy));                                    // E2
    e2b: assume (!(dsc_we && busy));
    e2c: assume (!start || (nops != 4'd0));
    e3: assume (!c_busy || c_legal);                                   // E3 to E9: the record the contract is at
  end

  // ------------------------------------------------------------------ ghost: the passes started 1 to 31 cycles ago
  logic [31:1] gv, gc, gl, gb;                         // pass; it ends a chain; it ends the layer; its bank
  logic [5:0]  gr [15];                                // its row tile (ages 1 to 14)
  logic [6:0]  dR;                                     // the running record's R
  logic        i_last;                                 // the pass now starting is the layer's last, by the sequencer's own counters
  logic [13:0] ge;                                     // addition or pooling: cycles since its first cycle in S_RUN
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) ge <= '0;
    else ge <= ((dut.st == 3'd4) && !dut.op_done) ? ge + 14'd1 : '0;
  end
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin gv <= '0; gc <= '0; gl <= '0; gb <= '0; for (int a = 0; a < 15; a++) gr[a] <= '0; end
    else if (dut.op_done) begin gv <= '0; gc <= '0; gl <= '0; gb <= '0; for (int a = 0; a < 15; a++) gr[a] <= '0; end
    else begin
      gv <= {gv[30:1], go};
      gc <= {gc[30:1], go && (7'(dut.i_r) + 7'd1 == dR)};
      gl <= {gl[30:1], go && i_last};
      gb <= {gb[30:1], xbank};
      gr[0] <= '0; gr[1] <= dut.i_r;
      for (int a = 2; a < 15; a++) gr[a] <= gr[a-1];
    end
  end

  // ------------------------------------------------------------------ the theorem
  `EVERY_CYCLE if (rst_n) begin
    a1_write: assert (xw_we == c_we);
    a1_bank:  assert (!xw_we || (xw_bank == c_wbank));
    a2_pass:  assert (go == c_go);
    a2_bank:  assert (!go || (xbank == c_gbank));
    a3_busy:  assert (busy == c_busy);
    a3_done:  assert (done == c_done);
    s1_lost:  assert (!err);
    for (int a = 1; a < 10; a++)                       // a pass started a cycles ago reads rows 8 g .. 8 g + 7 in cycle g + 2 after its start; a write covers up to 8 rows from xw_row
      /* s2_row */ assert (!(gv[a] && xw_we && (xw_bank == gb[a]) && (a <= int'((7'(xw_row) + 7'd7) >> 3) + 2)));
  end

`ifdef INV
  // ------------------------------------------------------------------ helper invariants
  // wl, nl: log2 of words per tap, taps per row tile; add, pool: no engine passes, len cycles; fc: the final layer; img: 3 rows per tap
  typedef struct packed {logic dense, gen, byt, img, fc, add, pool; logic [6:0] R, C, ow, oh, taps, nt; logic [2:0] wl, nl; logic [1:0] code; logic [13:0] len; logic legal;} shape_t;
  typedef struct packed {logic on; logic [5:0] oy, ox, c, r;} vec_t;      // a vector of the layer, in the order of work
  typedef struct packed {vec_t v; logic [5:0] k; logic bank;} word_t;     // a word of it, and the bank it goes to

  function automatic shape_t shape(input logic [31:0] w0, w6, w7);
    shape_t s;
    logic [2:0] m;
    logic old;
    logic [6:0] side;
    s.dense = (w0[1:0] == 2'd0) && w6[0]; s.gen = (w0[1:0] == 2'd0) && w6[25]; s.add = (w0[1:0] == 2'd1); s.pool = (w0[1:0] == 2'd2); s.fc = (w0[1:0] == 2'd3);
    old = (w0[1:0] == 2'd0) && !w6[0] && !w6[25]; s.code = w0[5:4];
    m = s.gen ? w7[24:22] : (s.code == 2'd0) ? 3'd0 : 3'(s.code) + 3'd1;
    s.byt = s.gen && (m == 3'd0); s.img = old && (s.code == 2'd0);
    side = 7'd1 << (4'd3 + 4'(w0[7:6]) - 4'(w0[3]));
    s.R = {1'b0, (s.dense || s.gen) ? w6[24:23] : 2'b00, w0[22:19]}; s.C = (s.dense || s.gen) ? {1'b0, w6[6:1]} : 7'(w0[25:23]);
    s.ow = s.gen ? 7'(w7[5:0]) + 7'd1 : old ? side : 7'd1; s.oh = s.gen ? 7'(w7[11:6]) + 7'd1 : old ? side : 7'd1; s.taps = s.gen ? 7'(w7[17:12]) + 7'd1 : w0[2] ? 7'd9 : 7'd1;
    s.wl = (m == 3'd0) ? 3'd0 : m - 3'd1; s.nl = (m == 3'd0) ? 3'd6 : 3'd4 - m; s.nt = 7'd1 << s.nl;
    s.len = s.pool ? 14'd526 : (14'd1 << (4'd5 + 4'({w0[7:6], 1'b0}) + ((w0[18:13] == 6'd15) ? 4'd4 : (w0[18:13] == 6'd31) ? 4'd5 : 4'd6))) + 14'd14;
    if (s.dense || s.gen)
      s.legal = (w0[3:0] == 4'd0) && (s.dense != s.gen) && (s.R != 7'd0) && (s.dense ? (s.C != 7'd0) : ((s.C == 7'd1) || (s.C == 7'd2) || (s.C == 7'd4)) && (m <= 3'd4) &&
                (20'(s.ow) * 20'(s.oh) * 20'(s.C) <= 20'd1024) && ((13'(s.R) << s.nl) >= 13'(s.taps)) && (((13'(s.R) - 13'd1) << s.nl) < 13'(s.taps)));
    else if (old)
      s.legal = !w6[0] && !w6[25] && (w0[7:6] != 2'd3) && (w0[2] || (s.code != 2'd0)) && ((s.C == 7'd1) || (s.C == 7'd2) || (s.C == 7'd4)) && !((w0[7:6] == 2'd2) && s.code[1]) &&
                (s.R == ((!w0[2] || (s.code == 2'd0)) ? 7'd1 : (s.code == 2'd1) ? 7'd3 : (s.code == 2'd2) ? 7'd5 : 7'd9)) && (w0[3] || (w0[7:6] != 2'd2) || (s.C == 7'd1));
    else if (s.add)
      s.legal = !w6[0] && !w6[25] && (w0[3:2] == 2'd0) && (w0[7:6] != 2'd3) && ((w0[18:13] == 6'd15) || (((w0[18:13] == 6'd31) || (w0[18:13] == 6'd63)) && (w0[7:6] != 2'd2)));
    else if (s.fc) s.legal = !w6[0] && !w6[25] && (w0[3:2] == 2'd0) && (s.code == 2'd3) && (s.R == 7'd1) && (s.C == 7'd1);
    else s.legal = !w6[0] && !w6[25] && (w0[3:2] == 2'd0);
    return s;
  endfunction
  function automatic logic [6:0] nwords(input shape_t s, input logic [5:0] r);     // words of row tile r
    logic [12:0] left;
    left = 13'(s.taps) - (13'(r) << s.nl);
    if (s.dense) return 7'd1 << s.code;
    return 7'(((left > 13'(s.nt)) ? s.nt : 7'(left)) << s.wl);
  endfunction
  function automatic vec_t nextv(input shape_t s, input vec_t v);
    vec_t n;
    n = v;
    if (7'(v.r) + 7'd1 != s.R) n.r = v.r + 6'd1;
    else begin
      n.r = '0;
      if (7'(v.c) + 7'd1 != s.C) n.c = v.c + 6'd1;
      else begin
        n.c = '0;
        if (7'(v.ox) + 7'd1 != s.ow) n.ox = v.ox + 6'd1;
        else begin n.ox = '0; if (7'(v.oy) + 7'd1 != s.oh) n.oy = v.oy + 6'd1; else n.on = 1'b0; end
      end
    end
    return n;
  endfunction
  function automatic word_t nextw(input shape_t s, input word_t w);
    word_t n;
    n = w;
    if (7'(w.k) + 7'd1 != nwords(s, w.v.r)) n.k = w.k + 6'd1; else begin n.k = '0; n.v = nextv(s, w.v); n.bank = ~w.bank; end
    return n;
  endfunction
  function automatic logic samev(input vec_t a, input vec_t b); return (a.on == b.on) && (!a.on || (a == b)); endfunction
  function automatic logic inrange(input shape_t s, input vec_t v);
    return !v.on || ((7'(v.oy) < s.oh) && (7'(v.ox) < s.ow) && (7'(v.c) < s.C) && (7'(v.r) < s.R));
  endfunction

  localparam logic [2:0] S_IDLE = 3'd0, S_FETCH = 3'd1, S_LOAD = 3'd2, S_GO = 3'd3, S_RUN = 3'd4;   // the order of the sequencer's state list
  logic [2:0] st;
  assign st = 3'(dut.st);
  shape_t s;                                           // the sequencer's running record
  vec_t   vi, vw, vi1, vi2;
  word_t  wc, wc1, wc2, wg;
  logic   run, tail;                                   // the sequencer runs a layer with engine passes; the layer's last pass has started
  logic   wrun, past, arun;                            // it runs an addition or a pooling; the contract has moved on to the next record; it runs any record
  logic [1:0] nfull;
  logic [13:0] later;
  logic [20:0] rem;                                    // chains whose last pass has not started
  logic [2:0] inpipe;                                  // chains whose last pass has started and whose last word is not yet written
  assign s    = shape(dut.dr[0], dut.dr[6], dut.dr[7]);
  assign dR   = s.R;
  assign arun = (st == S_RUN);
  assign wrun = arun && (s.add || s.pool);
  assign run  = arun && !wrun;
  assign past = wrun && (ge >= 14'd3);
  assign tail = |gl;
  assign vi   = '{on: dut.i_on, oy: dut.i_oy, ox: dut.i_ox, c: dut.i_c, r: dut.i_r};
  assign vi1  = nextv(s, vi);
  assign vi2  = nextv(s, vi1);
  assign i_last = !vi1.on;
  assign vw   = '{on: c.w_on, oy: c.w_oy, ox: c.w_ox, c: c.w_c, r: c.w_r};
  assign wc   = '{v: vw, k: c.w_k, bank: c.w_bank};
  assign wc1  = xw_we ? nextw(s, wc) : wc;                                // after the write of this cycle
  assign wc2  = dut.s1_v ? nextw(s, wc1) : wc1;                           // and the one behind it
  assign wg   = '{v: '{on: dut.g_on, oy: dut.g_oy, ox: dut.g_ox, c: dut.g_c, r: dut.g_r}, k: s.dense ? 6'(dut.g_w) : 6'((dut.g_k << s.wl) + 6'(dut.g_w)), bank: dut.g_bank};
  assign nfull = 2'(c.full[0]) + 2'(c.full[1]);
  assign later = 14'(6'(s.oh - 7'd1 - 7'(dut.i_oy))) * 14'(s.ow) + 14'(s.ow - 7'd1 - 7'(dut.i_ox));                 // positions after this one
  assign rem  = !dut.i_on ? 21'd0 : (s.dense ? 21'd0 : (s.C == 7'd1) ? 21'(later) : (s.C == 7'd2) ? 21'({later, 1'b0}) : 21'({later, 2'b00})) + 21'(s.C - 7'(dut.i_c));
  function automatic logic ad(input int d); return wrun && s.add && (ge >= 14'(d)) && (ge - 14'(d) < s.len - 14'd14); endfunction     // element pair ge - d is d cycles into the adder
  always_comb begin inpipe = '0; for (int a = 1; a <= 28; a++) inpipe += 3'(gc[a]); end

  `EVERY_CYCLE if (rst_n) begin
    // ---- records: what is fetched, loaded and run is what is stored
    r_nops: assert (!busy || ((c.nops == dut.nops) && (dut.op < dut.nops) && (c.lay_o < c.nops)));
    r_lay:  assert (!busy || (c.lay_o == (((tail || past) && (c.low == 14'd0)) ? dut.op + 4'd1 : dut.op)));
    r_fop:  assert (!(dut.fet_on || dut.nr_v) || !busy || (dut.fet_op == ((st == S_GO || arun) ? dut.op + 4'd1 : dut.op)));
    r_fet:  assert (!(dut.fet_on && dut.nr_v));
    for (int i = 0; i < 8; i++) if (i == 0 || i == 6 || i == 7) begin
      /* r_nr */ assert (!busy || !(dut.nr_v || (dut.fet_on && (3'(i) < dut.fet_w))) || (dut.nr[i] == dut.dsc_m[{dut.fet_op, 3'(i)}]));
      /* r_dr */ assert (!(st == S_GO || arun) || (dut.dr[i] == dut.dsc_m[{dut.op, 3'(i)}]));
    end
    r_legal: assert (!(st == S_GO || arun) || s.legal);
    r_next: assert (!(st == S_GO || arun) || ((dut.fet_on || dut.nr_v) == (5'(dut.op) + 5'd1 < 5'(dut.nops))));
    r_early: if (dut.fet_on && run) assert ((dut.fet_w != 3'd0) && ((gv >> dut.fet_w) == '0));       // the next record is there long before it is needed
    r_earlyw: if (dut.fet_on && wrun) assert ((ge < 14'd7) && (14'(dut.fet_w) == ge + 14'd1));
    r_go:   assert (!(st == S_GO) || !dut.fet_on || (dut.fet_w == 3'd0));
    r_st:   assert ((st == S_IDLE) || (st == S_FETCH) || (st == S_LOAD) || (st == S_GO) || arun);

    // ---- the head of a layer: the contract's countdown and the sequencer's states
    h_fetch: if (st == S_FETCH) assert (dut.nr_v ? (!dut.fet_on && (c.lead == 14'd5)) : (dut.fet_on && (c.lead == 14'd13 - 14'(dut.fet_w))));
    h_load: if (st == S_LOAD) assert (dut.nr_v && !dut.fet_on && (c.lead == 14'd4));
    h_go:   if (st == S_GO) assert (c.lead == 14'd3);
    h_run:  if (run && !tail) assert ((c.lead <= 14'd2) && (c.low == 14'd0));
    h_two:  if (run && (c.lead == 14'd2)) assert (dut.g_on && !dut.g_vec && (wg.v.r == '0) && (dut.occ == 2'b00) && !dut.s1_v && !xw_we);
    h_one:  if (run && (c.lead == 14'd1)) assert (dut.s1_v && !xw_we);
    h_zero: if (busy && (c.lead != 14'd0)) assert (c.w_on && (c.w_k == '0) && (vw == {1'b1, 24'd0}) && !c.w_bank && !c.i_bank && (c.used == 2'b00) && (c.full == 2'b00));
    h_cool: if ((c.lead <= 14'd5) && (c.lead != 14'd0)) assert ((c.cool[0] == 2'd0) && (c.cool[1] == 2'd0) && (c.gap == 4'd0));
    h_head: if (!run) assert ((gv == '0) && !dut.g_on && !dut.i_on && !dut.s1_v && !xw_we && (dut.occ == 2'b00) && (dut.full == 2'b00));
    h_low:  if (!arun) assert (c.low == 14'd0);
    h_ge:   if (!arun) assert (ge == 14'd0);
    h_idle: if (!busy) assert ((c.lead == 14'd0) && (c.used == 2'b00) && (c.full == 2'b00) && (c.cool[0] == 2'd0) && (c.cool[1] == 2'd0) && (c.gap == 4'd0) && !c.w_on);

    // ---- the tail: the last pass started a cycles ago
    for (int a = 1; a < 32; a++) if (gl[a]) begin
      /* l_run */ assert (run && gc[a] && gv[a] && !dut.i_on && !dut.g_on && !dut.s1_v && !xw_we && (dut.full == 2'b00) && (dut.occ == 2'b00));
      /* l_time */ assert ((c.low == 14'd0) ? ((int'(c.lead) == (s.fc ? 34 : 37) - a) && (dut.op + 4'd1 < dut.nops) && (dut.op != 4'd15)) : ((int'(c.low) == (s.fc ? 29 : 32) - a) && (c.lead == 14'd0) && !c.w_on && (dut.op + 4'd1 == dut.nops)));
      for (int b = 1; b < a; b++) /* l_young */ assert (!gv[b]);
      /* l_fc */ assert (!s.fc || (a <= 28));
    end
    l_low:  if (c.low != 14'd0) assert ((tail || past) && (c.used == 2'b00) && (c.full == 2'b00));
    l_on:   if (run) assert (dut.i_on != tail);

    // ---- the gather runs two cycles ahead of the engine writes
    g_same: if (run && !tail) assert (samev(wc2.v, wg.v) && (!wg.v.on || ((wc2.k == wg.k) && (wc2.bank == wg.bank))));
    g_in:   if (run && !tail) assert (inrange(s, wg.v) && inrange(s, vw));
    g_kc:   if (run && !tail && c.w_on) assert (7'(c.w_k) < nwords(s, c.w_r));
    g_off:  assert (c.w_on || (c.w_k == '0));
    g_w1:   if (xw_we) assert (c.w_on && (dut.xw_last == (7'(c.w_k) + 7'd1 == nwords(s, c.w_r))) && (xw_bank == c.w_bank) && (xw_row == (s.byt ? c.w_k : s.img ? 6'(c.w_k + (c.w_k << 1)) : 6'(c.w_k << 3))));
    g_w2:   if (dut.s1_v) assert (wc1.v.on && (dut.s1_last == (7'(wc1.k) + 7'd1 == nwords(s, wc1.v.r))) && (dut.s1_bank == wc1.bank) && (dut.s1_row == (s.byt ? wc1.k : s.img ? 6'(wc1.k + (wc1.k << 1)) : 6'(wc1.k << 3))));
    g_vec:  if (run) assert (dut.g_vec ? (dut.g_on && (wg.k != '0)) : ((dut.g_w == '0) && (dut.g_k == '0)));
    g_cnt:  if (run && dut.g_on) assert (s.dense ? ((dut.g_k == '0) && (4'(dut.g_w) < (4'd1 << s.code))) :
                                         ((4'(dut.g_w) < (4'd1 << s.wl)) && (7'(dut.g_k) < s.nt) && ((13'(dut.g_r) << s.nl) + 13'(dut.g_k) < 13'(s.taps)) &&
                                          (!s.gen || (13'(dut.g_gc.t) == (13'(dut.g_r) << s.nl) + 13'(dut.g_k)))));

    // ---- banks
    for (int b = 0; b < 2; b++) begin
      /* b_occ */ assert (dut.occ[b] == (c.used[b] || (xw_we && (xw_bank == 1'(b))) || (dut.s1_v && (dut.s1_bank == 1'(b)))));
      /* b_full */ assert (dut.full[b] == c.full[b]);
      /* b_used */ assert (c.used[b] == (c.full[b] || ((c.w_k != '0) && (c.w_bank == 1'(b)))));
      /* b_cool */ assert (c.cool[b] == ((gv[1] && (gb[1] == 1'(b))) ? 2'd2 : (gv[2] && (gb[2] == 1'(b))) ? 2'd1 : 2'd0));
    end
    b_open: assert ((c.w_k == '0) || !c.full[c.w_bank]);
    b_wait1: if (run && dut.g_on && !dut.g_vec && !dut.s1_v && (c.lead == 14'd0)) assert (dut.occ[dut.g_bank] || (c.cool[dut.g_bank] == 2'd2));
    b_wait2: if (run && !tail && c.w_on && !xw_we && (c.lead == 14'd0)) assert ((c.w_k == '0) && (c.used[c.w_bank] || (c.cool[c.w_bank] != 2'd0)));
    b_free1: if (dut.s1_v && (wc1.k == '0)) assert ((c.cool[wc1.bank] <= 2'd1) && !(c.used[wc1.bank]));
    b_free2: if (xw_we && (c.w_k == '0)) assert ((c.cool[c.w_bank] == 2'd0) && !c.used[c.w_bank]);
    b_mid1:  if (run && dut.g_vec) assert (dut.s1_v);
    b_mid2:  if (dut.s1_v && (wc1.k != '0)) assert (xw_we);

    // ---- passes follow the vectors
    i_bank: if (run && !tail) assert ((c.i_bank == dut.i_bank) && (c.w_bank == (c.i_bank ^ nfull[0])) && ((nfull != 2'd1) || c.full[c.i_bank]));
    i_vec:  if (run && !tail) assert (samev(vw, (nfull == 2'd0) ? vi : (nfull == 2'd1) ? vi1 : vi2) && inrange(s, vi) && ((nfull != 2'd2) || vi1.on));
    i_gap:  assert (5'(c.gap) == eng.gap);
    for (int a = 1; a < 32; a++) begin
      /* p_tag */ assert ((!gc[a] || gv[a]) && (!gl[a] || gc[a]));
      for (int b = a + 1; (b <= a + 8) && (b < 32); b++) /* p_gap */ assert (!(gv[a] && gv[b]));          // passes start at least 9 cycles apart
    end
    for (int a = 1; a < 9; a++) /* p_eng */ assert (!gv[a] || (eng.gap == 5'(9 - a)));
    p_rdy: assert ((eng.gap == 5'd0) == (gv[8:1] == '0));

    // ---- the engine's pipeline is the history of the passes
    n_iss:  assert (eng.issuing == (|gv[8:1]));
    // NOR branch: the two new registers keep their reset values (C = 1, and the harness never programs or erases;
    // st 0 = S_IDLE of rtl/nor_flash.sv). Asserted and proved like every helper statement; nothing is assumed.
    n_swait: assert (eng.swait == '0);
`ifdef SIM
    n_nor:   assert (!busy || (eng.i_nor.st == 3'd0));   // R6's simulation programs the weights before the run: idle during it
    // NOR version 2: the PIM arrays' write and pending-read registers stay idle (no program in the proof; L = 1).
    // Asserted and proved like every helper statement (docs/nor/NOR2_GATES.md, V7).
    n_arr:   assert (!busy || (!eng.i_nor.g_arr[0].i_arr.wbusy && !eng.i_nor.g_arr[1].i_arr.wbusy && !eng.i_nor.g_arr[2].i_arr.wbusy && !eng.i_nor.g_arr[3].i_arr.wbusy &&
                     !eng.i_nor.g_arr[0].i_arr.pend && !eng.i_nor.g_arr[1].i_arr.pend && !eng.i_nor.g_arr[2].i_arr.pend && !eng.i_nor.g_arr[3].i_arr.pend));
`else
    n_nor:   assert (eng.i_nor.st == 3'd0);
    // NOR version 2: the PIM arrays' write and pending-read registers stay idle (no program in the proof; L = 1).
    // Asserted and proved like every helper statement (docs/nor/NOR2_GATES.md, V7).
    n_arr:   assert (!eng.i_nor.g_arr[0].i_arr.wbusy && !eng.i_nor.g_arr[1].i_arr.wbusy && !eng.i_nor.g_arr[2].i_arr.wbusy && !eng.i_nor.g_arr[3].i_arr.wbusy &&
                     !eng.i_nor.g_arr[0].i_arr.pend && !eng.i_nor.g_arr[1].i_arr.pend && !eng.i_nor.g_arr[2].i_arr.pend && !eng.i_nor.g_arr[3].i_arr.pend);
`endif
    n_v:    assert ((eng.v1 == (|gv[9:2])) && (eng.v2 == (|gv[10:3])) && (eng.v3 == (|gv[11:4])) && (eng.v4 == (|gv[12:5])));
    for (int a = 1; a < 9; a++) /* n_grp */ assert (!gv[a] || ((eng.grp == 3'(a - 1)) && (eng.dm8_q == 5'd1)));
    n_last: assert (((eng.v1 && eng.m1.last) == gv[9]) && ((eng.v2 && eng.m2.last) == gv[10]) && ((eng.v3 && eng.m3.last) == gv[11]) && ((eng.v4 && eng.m4.last) == gv[12]));
    n_dm:   assert ((!eng.v1 || (eng.m1.dm8 == 5'd1)) && (!eng.v2 || (eng.m2.dm8 == 5'd1)) && (!eng.v3 || (eng.m3.dm8 == 5'd1)) && (!eng.v4 || (eng.m4.dm8 == 5'd1)));
    n_pend: assert ((eng.pending == (gv[13] || gv[14])) && (!eng.pending || (eng.wait_cnt == 5'(gv[13]))));

    // ---- results: the chain counter, the requantiser and the write-back follow the same history
    for (int a = 1; a < 15; a++) if (gv[a]) begin
      /* d_tag */ assert ((gc[a] == (7'(gr[a]) + 7'd1 == s.R)) && (7'(gr[a]) < s.R));
      for (int b = a + 1; b < 15; b++) if (gv[b]) /* d_seq */ assert (gr[a] == (gc[b] ? 6'd0 : gr[b] + 6'd1));
      if ((gv[14:1] >> a) == '0) /* d_old */ assert (dut.d_r == gr[a]);                                  // the oldest pass in flight
      if ((a == 1) || ((gv & ((31'd1 << (a - 1)) - 31'd1)) == '0)) /* d_new */ assert (!dut.i_on || (dut.i_r == (gc[a] ? 6'd0 : gr[a] + 6'd1)));
    end
    d_none: if (run && (gv[14:1] == '0) && dut.i_on) assert (dut.d_r == dut.i_r);
    q_lat:  assert (dut.lat_v == gc[15]);
    q_on:   assert (dut.rq_on == ((|gc[20:16]) || (!s.fc && (|gc[23:21]))));                       // the final layer has 5 pairs, every other chain 8
    q_t:    assert ((dut.t1.v == ((|gc[21:17]) || (!s.fc && (|gc[24:22])))) && (dut.t2.v == ((|gc[22:18]) || (!s.fc && (|gc[25:23])))) &&
                    (dut.t3.v == ((|gc[23:19]) || (!s.fc && (|gc[26:24])))) && (dut.t4.v == ((|gc[24:20]) || (!s.fc && (|gc[27:25])))) && (dut.t5.v == ((|gc[25:21]) || (!s.fc && (|gc[28:26])))));
    for (int a = 0; a < 8; a++) begin
      /* q_i */ assert (!gc[16 + a] || (s.fc && (a > 4)) || (dut.rq_i == 3'(a)));
      /* q_ti */ if (!s.fc || (a < 5)) assert ((!gc[17 + a] || (dut.t1.i == 3'(a))) && (!gc[18 + a] || (dut.t2.i == 3'(a))) && (!gc[19 + a] || (dut.t3.i == 3'(a))) && (!gc[20 + a] || (dut.t4.i == 3'(a))) && (!gc[21 + a] || (dut.t5.i == 3'(a))));
    end
    q_left: if (run && !s.fc) assert (21'(dut.res_left) == rem + 21'(inpipe));
    q_one:  if (run && s.fc) assert (gc == gl);                                                          // the final layer is one pass
    q_end:  assert ((dut.o_last_q == (s.fc ? gl[26] : gl[29])) && (dut.o_last_q2 == (s.fc ? gl[27] : gl[30])) && (dut.conv_end == (s.fc ? gl[28] : gl[31])));

    // ---- additions and pooling: everything follows the cycle counter ge
    w_time: if (wrun) assert ((ge <= s.len - 14'd4) && (past ? ((c.low == 14'd0) ? ((c.lead == s.len + 14'd2 - ge) && (dut.op + 4'd1 < dut.nops) && (dut.op != 4'd15)) :
                                                            ((c.low == s.len - 14'd3 - ge) && (c.lead == 14'd0) && !c.w_on && (dut.op + 4'd1 == dut.nops))) :
                                                           ((c.lead == 14'd2 - ge) && (c.low == 14'd0) && c.w_on)));
    w_none: if (wrun) assert ((c.used == 2'b00) && (c.full == 2'b00) && (c.cool[0] == 2'd0) && (c.cool[1] == 2'd0) && (c.gap == 4'd0) && (c.w_k == '0));
    w_done: if (wrun) assert (dut.op_done == (ge == s.len - 14'd4));
    w_add:  assert ((dut.a_run == ad(0)) && (!dut.a_run || ({dut.a_w, dut.a_sub} == 13'(ge))));
    w_b1:   assert ((dut.b1_v == ad(1)) && (!dut.b1_v || ({dut.b1_w, dut.b1_sub} == 13'(ge - 14'd1))));
    for (int j = 0; j < 8; j++) /* w_av */ assert ((dut.av[j] == ad(j + 2)) && (!dut.av[j] || ({dut.aw_w[j], dut.asub[j]} == 13'(ge - 14'(j + 2)))));
    w_aw:   assert ((dut.aw_v == (ad(10) && (2'(ge - 14'd10) == 2'd3))) && (!dut.aw_v || (dut.aw_wa == 11'((ge - 14'd10) >> 2))));
    w_aend: assert (dut.add_end == (wrun && s.add && (ge == s.len - 14'd4)));
    w_pool: assert ((dut.p_run == (wrun && s.pool && (ge <= 14'd521))) && (dut.p_done == (wrun && s.pool && (ge == 14'd522))));
    w_pw:   if (dut.p_run) assert ((dut.p_w == ((ge < 14'd512) ? 10'(ge) : 10'd512)) && (dut.p_v1 == ((ge >= 14'd1) && (ge <= 14'd512))) && (dut.p_st == 4'(ge >= 14'd514)) &&
                                   ((ge < 14'd514) || (dut.p_c == 3'(ge - 14'd514))));

    // ---- S2: a word n written into a bank comes at least n + 3 cycles after the pass that read its old contents
    for (int a = 1; a < 11; a++) if (gv[a]) /* s_age */ assert (!((c.w_bank == gb[a]) && (c.w_k != '0)) || (int'(c.w_k) + 3 <= a));
  end
`else
  assign dR = {1'b0, dut.o_R};
  assign i_last = 1'b0;
`endif
endmodule

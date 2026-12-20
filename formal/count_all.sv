// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// The cycle formulas of docs/FORMAL_NET2_PLAN.md beside the contract machine (formal/contract_all.sv), every mode of cim_gseq. A run takes 9 + the sum over its records of
//     convolution or dense layer, any mode  (n - 1) * max(9, w) + w + 37      n: passes = positions * column tiles * row tiles; w: input words of the first pass
//     addition of two H x H x C maps        H * H * C / 2 + 14
//     pooling, 8 x 8 x 64                   526
//     final layer, 64 -> 10                 42
// cycles from start_i to busy_o low, all from the record's fields alone (module formula_all). Everything here is asserted, nothing is assumed. Helper invariants (h_*, i_*)
// make the theorem (t_*) inductive; they are proved with it. This is formal/count.sv extended. Four switches change a formula on purpose (gate R6): BAD_36, BAD_LAST,
// BAD_FC, BAD_ADD.
`ifndef EVERY_CYCLE
`ifdef SIM                                              // formal/tb_all.sv: look once per cycle, just before the clock edge
`define EVERY_CYCLE always @(posedge clk)
`else
`define EVERY_CYCLE always_comb
`endif
`endif
module formula_all (
    input  logic [31:0] w0_i, w6_i, w7_i,
    output logic        waits_o, fc_o,                   // an operation without engine passes; the final layer
    output logic [6:0]  R_o, C_o, ow_o, oh_o,            // row tiles, column tiles, output columns and rows
    output logic [16:0] n_o,                             // passes
    output logic [6:0]  w_o, m_o,                        // words of the first pass; cycles per pass
    output logic [11:0] cr_o,                            // passes per position
    output logic [16:0] xcr_o,                           // passes per output row
    output logic [39:0] cyc_o);
  logic dense, gen;                                      // dense mode, general convolution mode; neither: ResNet8's operations
  logic [2:0] mode;
  logic [6:0] H, taps, nt, wpp, wl;
  logic [7:0] ch;
  logic [39:0] conv;
  assign dense   = (w0_i[1:0] == 2'd0) && w6_i[0];
  assign gen     = (w0_i[1:0] == 2'd0) && w6_i[25];
  assign fc_o    = (w0_i[1:0] == 2'd3);
  assign waits_o = (w0_i[1:0] == 2'd1) || (w0_i[1:0] == 2'd2);
  assign H       = 7'd8 << w0_i[7:6];                                 // ResNet8's operations: square maps of 8, 16 or 32
  assign ch      = 8'(w0_i[18:13]) + 8'd1;                            // output channels
  assign R_o     = (dense || gen) ? {1'b0, w6_i[24:23], w0_i[22:19]} : 7'(w0_i[22:19]);
  assign C_o     = (dense || gen) ? {1'b0, w6_i[6:1]} : 7'(w0_i[25:23]);
  assign ow_o    = (dense || fc_o) ? 7'd1 : gen ? 7'(w7_i[5:0]) + 7'd1 : H >> w0_i[3];
  assign oh_o    = (dense || fc_o) ? 7'd1 : gen ? 7'(w7_i[11:6]) + 7'd1 : H >> w0_i[3];
  assign taps    = gen ? 7'(w7_i[17:12]) + 7'd1 : w0_i[2] ? 7'd9 : 7'd1;
  assign mode    = gen ? w7_i[24:22] : (w0_i[5:4] == 2'd0) ? 3'd0 : 3'(w0_i[5:4]) + 3'd1;
  assign nt      = (mode == 3'd0) ? 7'd64 : 7'd8 >> (mode - 3'd1);      // taps per row tile
  assign wpp     = (mode == 3'd0) ? 7'd1  : 7'd1 << (mode - 3'd1);      // words per tap
  assign w_o     = dense ? 7'd1 << w0_i[5:4] : 7'(((taps > nt) ? nt : taps) * wpp);
  assign cr_o    = 12'(C_o) * 12'(R_o);
  assign xcr_o   = 17'(ow_o) * 17'(cr_o);
  assign n_o     = 17'(oh_o) * xcr_o;
  assign m_o     = (wl > 7'd9) ? wl : 7'd9;
`ifdef BAD_LAST
  assign wl      = dense ? w_o : 7'((taps - 7'((R_o - 7'd1) * nt)) * wpp);
`else
  assign wl      = w_o;
`endif
`ifdef BAD_36
  assign conv    = 40'(n_o - 17'd1) * 40'(m_o) + 40'(wl) + 40'd36;
`else
  assign conv    = 40'(n_o - 17'd1) * 40'(m_o) + 40'(wl) + 40'd37;
`endif
  always_comb case (w0_i[1:0])
    2'd0: cyc_o = conv;
`ifdef BAD_ADD
    2'd1: cyc_o = ((40'(H) * 40'(H) * 40'(ch)) >> 1) + 40'd13;
`else
    2'd1: cyc_o = ((40'(H) * 40'(H) * 40'(ch)) >> 1) + 40'd14;
`endif
    2'd2: cyc_o = 40'd526;
`ifdef BAD_FC
    default: cyc_o = 40'd45;
`else
    default: cyc_o = 40'd42;
`endif
  endcase
endmodule

module count_all (
    input logic        clk, rst_n, start, busy, done,
    input logic [3:0]  nops, lay,
    input logic [31:0] w0, w6, w7,                       // the record the contract is at
    input logic        legal, we, go, w_on, w_bank, i_bank, v_end, last_go,
    input logic        fin,                              // the contract is done with the record: its last pass starts, or its wait begins
    input logic [1:0]  used, full, cool0, cool1,
    input logic [3:0]  gap,
    input logic [13:0] lead, low,
    input logic [5:0]  w_oy, w_ox, w_c, w_r, w_k,
    input logic [6:0]  words);
  logic [16:0] n, xcr;
  logic [6:0]  w, m, R, C, ow, oh;
  logic        waits, fc;
  logic [11:0] cr;
  logic [39:0] cyc;
  formula_all f (.w0_i(w0), .w6_i(w6), .w7_i(w7), .waits_o(waits), .fc_o(fc), .R_o(R), .C_o(C), .ow_o(ow), .oh_o(oh), .n_o(n), .w_o(w), .m_o(m), .cr_o(cr), .xcr_o(xcr), .cyc_o(cyc));

  // ------------------------------------------------------------------ the clock and the sum, from the ports alone
  logic [39:0] t, sum;                                   // cycles since the start; 9 + the formula of the records finished so far
  logic [4:0]  idx;                                      // records added so far
  logic        busy_q;
  always_ff @(posedge clk) begin
    busy_q <= rst_n && busy;
    if (!rst_n) begin t <= '0; sum <= '0; idx <= '0; end
    else if (start && !busy) begin t <= 40'd1; sum <= 40'd9; idx <= '0; end
    else begin
      if (busy) t <= t + 40'd1;
      if (fin) begin sum <= sum + cyc; idx <= idx + 5'd1; end            // the record is added, once
    end
  end

  `EVERY_CYCLE if (rst_n) begin
    t_sum:  assert (!done || ((t == sum) && (idx == {1'b0, nops})));     // a run ends exactly when the formula says, with every record added
    t_rec:  assert (!fin || (idx == {1'b0, lay}));                       // the record added is number idx: 0, 1, 2, ...
    t_done: assert (done == (busy_q && !busy));                          // done_o marks the cycle in which busy_o falls, and no other
    t_ends: assert (!busy || (t < 40'h1_0000_0000));                         // t grows in every busy cycle, so every run ends
  end

`ifdef INV
  // ------------------------------------------------------------------ helper invariants
  logic [23:0] jp, dn;                                   // passes started, vectors written, in this layer
  logic [23:0] ac, ax, ay;                               // c * R, ox * C * R and oy * ow * C * R, added up step by step
  logic [39:0] jm;                                       // passes started times m, added up
  logic [1:0]  nfull;
  logic [6:0]  rest;
  logic        inl, inw;                                 // in a layer that still has passes to start; before the wait of an addition or a pooling
  assign nfull = 2'(full[0]) + 2'(full[1]);
  assign rest  = words - 7'(w_k);
  assign inl   = busy && (low == 14'd0) && !waits;
  assign inw   = busy && (low == 14'd0) && waits;
  always_ff @(posedge clk) begin
    if (!rst_n || (start && !busy) || fin) begin jp <= '0; dn <= '0; ac <= '0; ax <= '0; ay <= '0; jm <= '0; end
    else begin
      if (go) begin jp <= jp + 24'd1; jm <= jm + 40'(m); end
      if (we && v_end) begin
        dn <= dn + 24'd1;
        if (7'(w_r) + 7'd1 == R) begin
          ac <= ac + 24'(R);
          if (7'(w_c) + 7'd1 == C) begin
            ac <= '0; ax <= ax + 24'(cr);
            if (7'(w_ox) + 7'd1 == ow) begin ax <= '0; ay <= ay + 24'(xcr); end
          end
        end
      end
    end
  end
  logic [39:0] wait_w, next_go;                          // cycles until the next pass has its inputs; the cycle of the next pass
  assign wait_w  = (nfull != 2'd0) ? 40'd0 : 40'(lead) + 40'(rest);
  assign next_go = t + ((40'(gap) > wait_w) ? 40'(gap) : wait_w);

  `EVERY_CYCLE if (rst_n) begin
    // ---- the contract machine's own state
    h_lay:   assert (!busy || ((lay < nops) && ((low != 14'd0) ? (idx == 5'(lay) + 5'd1) && (idx == 5'(nops)) : (idx == 5'(lay)))));
    h_idle:  assert (busy || (!w_on && (used == 2'b00) && (full == 2'b00) && (cool0 == 2'd0) && (cool1 == 2'd0) && (gap == 4'd0) && (lead == 14'd0) && (low == 14'd0)));
    h_low:   assert ((low == 14'd0) || (busy && !w_on && (used == 2'b00) && (full == 2'b00) && (lead == 14'd0) && ((gap == 4'd0) || (14'(gap) + 14'd20 <= low))));
    h_lead:  assert ((lead == 14'd0) || (busy && w_on && (used == 2'b00) && (full == 2'b00) && (dn == '0) && (jp == '0) && ((gap == 4'd0) || (14'(gap) + 14'd25 <= lead))));
    h_wk:    assert (!(w_on && inl) || (7'(w_k) < words));
    h_wk0:   assert (w_on || (w_k == '0));
    h_range: assert (!(w_on && inl) || ((7'(w_r) < R) && (7'(w_c) < C) && (7'(w_ox) < ow) && (7'(w_oy) < oh)));
    h_used0: assert (used[0] == (full[0] || ((w_k != '0) && !w_bank)));
    h_used1: assert (used[1] == (full[1] || ((w_k != '0) && w_bank)));
    h_open:  assert ((w_k == '0) || !full[w_bank]);
    h_bank:  assert (!inl || ((w_bank == (i_bank ^ nfull[0])) && ((nfull != 2'd1) || full[i_bank])));
    h_cool0: assert ((cool0 == 2'd0) || ((4'(cool0) + 4'd6 == gap) && (!inl || i_bank || (lead != 14'd0))));
    h_cool1: assert ((cool1 == 2'd0) || ((4'(cool1) + 4'd6 == gap) && (!inl || !i_bank || (lead != 14'd0))));
    h_some:  assert (!inl || w_on || (nfull != 2'd0));
    h_wait:  assert (!inw || (w_on && (w_k == '0) && (used == 2'b00) && (full == 2'b00) && (dn == '0) && (jp == '0) && ((lead != 14'd0) || (gap == 4'd0))));
    h_left:  assert ((low == 14'd0) || ((dn == '0) && (jp == '0)));
    // ---- how many vectors are written and how many passes have started
    i_ac:    assert (!(inl && w_on) || ((ac == 24'(12'(w_c) * 12'(R)))));
    i_ax:    assert (!(inl && w_on) || ((ax == 24'(18'(w_ox) * 18'(cr)))));
    i_cend:  assert (!(inl && w_on && (7'(w_c) + 7'd1 == C)) || (ac + 24'(R) == 24'(cr)));
    i_xend:  assert (!(inl && w_on && (7'(w_ox) + 7'd1 == ow)) || (ax + 24'(cr) == 24'(xcr)));
    for (int k = 0; k < 64; k++) begin                   // one statement per output row, so that the solver multiplies by a constant
      /* i_ay */ assert (!(inl && w_on && (w_oy == 6'(k))) || (ay == 24'(k) * 24'(xcr)));
      /* i_yend */ assert (!(inl && w_on && (w_oy == 6'(k)) && (oh == 7'(k + 1))) || (ay + 24'(xcr) == 24'(n)));
      /* i_ybit */ assert (!(inl && w_on && (w_oy == 6'(k))) || !ay[23]);
    end
    i_don_r: assert (!(inl && w_on && (w_r != '0)) || (dn == ay + ax + ac + 24'(w_r)));                                  // by the counter that moved last
    i_don_c: assert (!(inl && w_on && (w_r == '0) && (w_c != '0)) || (dn == ay + ax + ac));
    i_don_x: assert (!(inl && w_on && (w_r == '0) && (w_c == '0) && (w_ox != '0)) || ((dn == ay + ax) && (ac == '0)));
    i_don_y: assert (!(inl && w_on && (w_r == '0) && (w_c == '0) && (w_ox == '0)) || ((dn == ay) && (ac == '0) && (ax == '0)));
    for (int k = 0; k < 64; k++) begin
      /* i_doff */ assert (!(inl && !w_on && (oh == 7'(k + 1))) || (dn == 24'(n)));
      /* i_jlast */ assert (!(inl && !w_on && (oh == 7'(k + 1)) && (nfull == 2'd1)) || (jp + 24'd1 == 24'(n)));
    end
    i_jp:    assert (!inl || ((25'(dn) == 25'(jp) + 25'(nfull))));
    i_jroom: assert (!inl || (jp < 24'hF0_0000));                                                                        // no counter wraps
    i_jm9:   assert (!(inl && (m == 7'd9)) || (jm == 40'({jp, 3'd0}) + 40'(jp)));
    i_cyc9:  assert (!(inl && (m == 7'd9)) || (cyc == 40'({n - 17'd1, 3'd0}) + 40'(n - 17'd1) + 40'(w) + (fc ? 40'd34 : 40'd37)));
    for (int v = 10; v <= 64; v++) begin                 // one statement per pace; the last pass is pass number n - 1
      /* i_jm */ assert (!(inl && (m == 7'(v))) || (jm == 40'(jp) * 40'(v)));
      /* i_last */ assert (!(inl && !w_on && (nfull == 2'd1) && (m == 7'(v))) || (jm + 40'(w) + 40'd37 == cyc));
    end
    i_lgo:   assert (!last_go || (jm + 40'(w) + (fc ? 40'd34 : 40'd37) == cyc));
    i_wmax:  assert (!busy || (w <= 7'd64));
    // ---- the widths of the vectors, and who sets the pace
    i_w:     assert (!(inl && w_on) || ((words != '0) && (words <= w) && (w <= 7'd64) && ((w <= 7'd9) || ((words == w) && (R == 7'd1)))));
    i_first: assert (!inl || (jp != '0) || ((nfull != 2'd2) && ((lead != 14'd0) || (gap == 4'd0)) && ((nfull == 2'd0) ? (w_r == '0) && w_on : (gap == 4'd0))));
    i_fast:  assert (!inl || (w > 7'd9) || (jp == '0) || (nfull != 2'd0) || (rest <= 7'(gap)));                         // the engine sets the pace
    i_slow:  assert (!inl || (w <= 7'd9) || ((nfull == 2'd0) ? ((gap == 4'd0) || (lead != 14'd0) || (7'(gap) < rest)) : ((nfull == 2'd1) && (w_k == '0) && (gap == 4'd0))));   // the fetch does
    // ---- the clock: the next pass starts in cycle sum + w + 5 + (passes started) * m
    i_time:  assert (!inl || (next_go == sum + 40'(w) + 40'd5 + jm));
    i_timew: assert (!inw || (t + 40'(lead) == sum + 40'd5));
    i_wcyc:  assert (!inw || (cyc <= 40'd8206));
    i_end:   assert ((low == 14'd0) || (t + 40'(low) == sum));
    i_sum:   assert (!(busy || done) || ((sum <= {11'd0, idx, 24'd9}) && (idx <= 5'd15)));
    i_busyq: assert (!busy || busy_q || (t == 40'd1));
  end
`endif
endmodule

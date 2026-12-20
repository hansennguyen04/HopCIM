// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// Theorems 1 and 2 of docs/FORMAL_SEQ_PLAN.md, stated on signals of rtl/cim_seq.sv. Used in two places with the same text: beside the RTL in the proof (formal/seq_formal.sv), and bound
// to the sequencer in the existing simulation benches (formal/seq_bind.sv, with SIM defined: looked at once per cycle, just before the clock edge).
// Four switches change a formula on purpose (gate Q6): BAD_22, BAD_UNIT, BAD_FC, BAD_ROW.
`ifndef EVERY_CYCLE
`ifdef SIM
`define EVERY_CYCLE always @(posedge clk)
`else
`define EVERY_CYCLE always_comb
`endif
`endif
module seq_total import contract_seq_pkg::*; (                        // the formulas: cycles from start_i to busy_o low
    input  logic       wp_i, only_i, frame_i, all_i,                  // window path; nothing after it; a new audio frame; all 49 rows computed
    input  logic [3:0] stop_i,
    output logic [17:0] total_o, wp_o, before_o [11]);                // all; the window path; the layers before layer l
  function automatic logic [17:0] layer_f(input int n, w, c, r); return 18'((n - 1) * 9 + w + c + (r + 1) / 2); endfunction
`ifdef BAD_22
  localparam int ENG = 23;
`else
  localparam int ENG = 22;
`endif
`ifdef BAD_UNIT
  localparam int UNIT = ENG;
`else
  localparam int UNIT = 9;
`endif
`ifdef BAD_FC
  localparam int RF = 16;
`else
  localparam int RF = 12;
`endif
`ifdef BAD_ROW
  localparam int RW = 95;
`else
  localparam int RW = 94;
`endif
  logic [3:0] last;                                                   // the last layer of the run
  always_comb begin
    before_o[0] = '0;
    for (int l = 0; l < 10; l++) before_o[l+1] = before_o[l] + ((l == 9) ? layer_f(1, 64, ENG, RF) : (l % 2 == 1) ? layer_f(1250, 9, UNIT, 1) : layer_f(500, 10, ENG, 16));
    last    = ((stop_i == 4'd0) || (stop_i > 4'd10)) ? 4'd9 : stop_i - 4'd1;
    wp_o    = !wp_i ? 18'd0 : 18'd70 + (frame_i ? 18'd41 : 18'd0) + (all_i ? 18'(RW * 49) : frame_i ? 18'(RW) : 18'd0);
    total_o = 18'd1 + wp_o + ((wp_i && only_i) ? 18'd0 : before_o[last + 4'd1]);
  end
endmodule

module seq_check import contract_seq_pkg::*; (
    input logic       clk, rst_n,
    input logic       start, wp, wp_only, wp_frame,                   // ports of cim_seq
    input logic [3:0] stop,
    input logic       busy, done, err, all_rows,
    input logic       xw_we, xw_bank, go, xbank,
    input logic [5:0] xw_row,
    input logic       lg_done, chg,                                   // the loudness step's answer
    input logic       issue, du,                                      // a pass starts (engine or unit); a layer on the unit
    input logic       i_b,
    input logic       c_v, g1_b, g_req,                               // the unit multiplies a word; its bank; the gather reads a word
    input logic [3:0] g1_k, g1_g, g_g,                                //   its tap and channel group
    input logic [6:0] g_p,
    input logic       dl_v, wv_q, dwu_done, gb_q,                     // weight store read, the register written; the unit's sums are taken, from bank gb_q
    input logic [3:0] wk_q, t_g,                                      //   for the pass of group t_g at position t_p
    input logic [8:0] dl_word,
    input logic [6:0] t_p,
    input logic [55:0] st_q, wsel,                                    // the store's word dl_word; the weights being multiplied
    input logic signed [8:0]  cx [7],                                 //   with these inputs
    input logic signed [19:0] dwu_res [7],                            // the sums handed over
    input logic       eng_done, q0_v, r0_v);                          // the engine's results are there; a result was taken into the first, the second converter

  // ------------------------------------------------------------------ the contract beside it
  state_t c; word_t w;
  logic c_go, c_gb, c_unit, c_busy, c_done;
  contract_seq i_c (.clk_i(clk), .rst_ni(rst_n), .start_i(start && !busy), .wp_i(wp), .wp_only_i(wp_only), .wp_frame_i(wp_frame), .stop_i(stop), .chg_i(chg), .s_o(c), .w_o(w),
      .go_o(c_go), .gbank_o(c_gb), .unit_o(c_unit), .busy_o(c_busy), .done_o(c_done));

  // ------------------------------------------------------------------ what happened before: notes of the checker, none of this is in the RTL
  logic [28:1] gv, gb;                                                // a pass started 1 to 28 cycles ago in this layer or row; its bank
  logic [6:0]  fill [2], fillw [2], size;                             // words written into a bank since its last pass (fillw: with the word of this cycle); words of a vector
  logic [1:0]  left [2], more;                                        // passes its vector still needs after the first one
  logic        pb;                                                    // the bank of a pass starting now
  logic        uq, uq_b; logic [3:0] uq_k, uq_g; logic [6:0] uq_p; logic [8:0] uq_w;       // the unit multiplied in the cycle before: the word, and the store word of its weights
  logic [6:0]  g1_p;                                                  // position of the word being multiplied
  logic [8:0]  rd_word, wtag [9];                                     // the store word read last; the store word in weight register k
  typedef struct packed {logic [3:0] g; logic [6:0] p; logic [3:0] n;} sum_t;
  sum_t        sums [2];                                              // per bank: the vector whose words 0 .. n - 1 are in the sums; n = 15: mixed
  logic [55:0] rd_data, wdata [9];                                    // the weights themselves, read from the store beside the RTL
  logic signed [19:0] cur [7], full [7];                              // the checker's own sums of input x weight: of the vector being multiplied, of the last complete one
  logic signed [16:0] prod [7];
  logic [2:0]  open; logic [5:0] owed; logic took_in;                 // passes without results yet; results of the last finished pass not taken yet; results arrive now
  assign took_in = c_unit ? dwu_done : (eng_done && (c.part != IDLE));      // between runs the engine serves the CPU
  logic        clr;
  for (genvar i = 0; i < 7; i++) assign prod[i] = 17'(cx[i]) * 17'($signed(wsel[8*i +: 8]));        // s3_value: these are the weights of the store's word
  assign clr  = lay_end(c) || (c.part == LAST);
  assign size = (c.part == ROW) ? 7'd40 : words(c);
  assign more = (c.part == ROW) ? 2'd1 : final_l(c) ? 2'd0 : 2'd3;
  assign pb   = go ? xbank : i_b;
  always_comb for (int b = 0; b < 2; b++) fillw[b] = fill[b] + 7'(xw_we && (xw_bank == b[0]));
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin gv <= '0; gb <= '0; uq <= 1'b0; open <= '0; owed <= '0; for (int b = 0; b < 2; b++) begin fill[b] <= '0; left[b] <= '0; end end
    else begin
      gv <= clr ? '0 : {gv[27:1], issue || go}; gb <= {gb[27:1], pb}; uq <= c_v;
      open <= open + 3'(issue || go) - 3'(took_in);
      owed <= (took_in && (c.part == NET)) ? (c_unit ? ((c.g == 4'd9) ? 6'd1 : 6'd7) : final_l(c) ? 6'd12 : 6'd16) : owed - 6'(q0_v) - 6'(r0_v);
      for (int b = 0; b < 2; b++) begin
        fill[b] <= (go && (xbank == b[0])) ? '0 : fillw[b];
        if (go && (xbank == b[0])) left[b] <= (fillw[b] != '0) ? more : left[b] - 2'd1;
      end
    end
  always_ff @(posedge clk) begin
    if (g_req) g1_p <= g_p;
    if (dl_v) begin rd_word <= dl_word; rd_data <= st_q; end
    if (wv_q && (wk_q < 4'd9)) begin wtag[wk_q] <= rd_word; wdata[wk_q] <= rd_data; end
    if (c_v) for (int i = 0; i < 7; i++)
      if (g1_k == 4'd8) full[i] <= cur[i] + 20'(prod[i]); else cur[i] <= ((g1_k == 4'd0) ? 20'sd0 : cur[i]) + 20'(prod[i]);
    if (c_v) begin
      uq_b <= g1_b; uq_k <= g1_k; uq_g <= g1_g; uq_p <= g1_p; uq_w <= (g1_k < 4'd9) ? wtag[g1_k] : '1;
      sums[g1_b] <= (g1_k == 4'd0) ? '{g: g1_g, p: g1_p, n: 4'd1} :
                    '{g: g1_g, p: g1_p, n: ((sums[g1_b].n == g1_k) && (sums[g1_b].g == g1_g) && (sums[g1_b].p == g1_p)) ? g1_k + 4'd1 : 4'd15};
    end
  end

  // ------------------------------------------------------------------ Theorem 1: every cycle
  `EVERY_CYCLE if (rst_n) begin
    a1_write: assert (xw_we == (w.v && !c_unit));                     // the engine's input writes: when, into which bank, from which row on
    a1_place: assert (!xw_we || ((xw_bank == w.bank) && (xw_row == row(c, w.k))));
    a1_unit:  assert (uq == (w.v && c_unit));                         // the unit multiplies a word one cycle before it counts as arrived
    a1_uword: assert (!uq || ({uq_b, uq_k, uq_g, uq_p} == {w.bank, w.k[3:0], w.g, w.p}));
    a2_pass:  assert (go == (c_go && !c_unit));
    a2_unit:  assert ((issue && du) == (c_go && c_unit));
    a2_bank:  assert (!(go || (issue && du)) || (pb == c_gb));
    a2_sums:  assert (dwu_done == (c_unit && gv[1]));                 // the unit hands its sums over in the cycle after the pass starts
    a3_busy:  assert (busy == c_busy);
    a3_done:  assert (done == c_done);
    a4_chg:   assert (lg_done == ((c.part == HEAD) && (c.n == 7'd1)));        // the one question about the audio is answered in this cycle
    s1_lost:  assert (!err);                                          // no result is lost: the RTL's own flag, and the checker's count: results arrive only for a pass that was started,
    s1_taken: assert (!took_in || ((open != '0) && (owed == 6'(q0_v) + 6'(r0_v))));                            // and only when all results before them are taken,
    s1_all:   assert (!clr || ((open == '0) && (owed == '0)));                                                 // and a layer or the window path ends only when nothing is open
    s2_full:  assert (!go || (fillw[xbank] == size) || ((fillw[xbank] == '0) && (left[xbank] != '0)));        // a pass reads a complete vector; nothing is written between its passes,
    s2_used:  assert (!(xw_we && (left[xw_bank] != '0)));                                                     // nor before its last pass has started,
    for (int a = 1; a < 10; a++) /* s2_read */ assert (!(gv[a] && xw_we && (xw_bank == gb[a])));              // nor while the engine still reads it (9 cycles)
    s3_weight: assert (!uq || (uq_w == store(c, w.g, w.k[3:0])));                                             // the weights of this layer, this group and this tap
    s3_value:  assert (!c_v || ((g1_k < 4'd9) && (wsel == wdata[g1_k])));                                     //   (the very bits the store held there when they were loaded)
    s4_sums:  assert (!dwu_done || ((sums[gb_q] == {c.g, c.p, 4'd9}) && (t_g == c.g) && (t_p == c.p)));       // all 9 words of the pass's own vector, no other, and stored as that vector's
    for (int i = 0; i < 7; i++) /* s4_value */ assert (!dwu_done || (dwu_res[i] == full[i]));                  //   (the values: the checker's own sums of the 9 products)
  end

  // ------------------------------------------------------------------ Theorem 2: totals, from the ports alone
  logic [17:0] t, total, wpc, bef [11];
  logic        q_wp, q_only, q_frame; logic [3:0] q_stop;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin t <= '0; q_wp <= 1'b0; q_only <= 1'b0; q_frame <= 1'b0; q_stop <= '0; end
    else if (start && !busy) begin t <= 18'd1; q_wp <= wp; q_only <= wp_only; q_frame <= wp_frame; q_stop <= stop; end
    else if (busy) t <= t + 18'd1;
  seq_total i_f (.wp_i(q_wp), .only_i(q_only), .frame_i(q_frame), .all_i(all_rows), .stop_i(q_stop), .total_o(total), .wp_o(wpc), .before_o(bef));
  `EVERY_CYCLE if (rst_n) begin
    t_total: assert (!done || (t == total));
    t_stop:  assert (!done || !busy);
  end
endmodule

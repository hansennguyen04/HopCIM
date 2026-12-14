// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// Activity counters for the energy estimate (docs/ENERGY_ESTIMATE.md, model/energy_est.py). Bound
// from outside the RTL, simulation only (sim/run_energy_counts.sh); they drive nothing in the design.
// Each block prints its counts at the end of the run as lines "EC <block> <name> <count>".
`timescale 1ns / 1ps

module ec_engine #(parameter int unsigned TW = 7) (
    input logic clk_i, input logic start_i, input logic ready_i, input logic [TW-1:0] tile_i,
    input logic [4:0] xbits_i, input logic xw_we_i, input logic [7:0] xw_mask_i, input logic x_we_i,
    input logic w_we_i
);
  longint unsigned pass[128][32];
  longint unsigned xw_rows = 0, x_rows = 0, w_words = 0;
  always_ff @(posedge clk_i) begin
    if (start_i && ready_i) pass[7'(tile_i)][xbits_i] <= pass[7'(tile_i)][xbits_i] + 1;
    if (xw_we_i) xw_rows <= xw_rows + longint'($countones(xw_mask_i));
    if (x_we_i && !xw_we_i) x_rows <= x_rows + 1;
    if (w_we_i) w_words <= w_words + 1;
  end
  final begin
    for (int t = 0; t < 128; t++) for (int b = 0; b < 32; b++)
      if (pass[t][b] != 0) $display("EC engine pass_t%0d_b%0d %0d", t, b, pass[t][b]);
    $display("EC engine xw_rows %0d", xw_rows);
    $display("EC engine x_rows %0d", x_rows);
    $display("EC engine w_words %0d", w_words);
  end
endmodule

module ec_seq (
    input logic clk_i, input logic run_i, input logic g_req_i, input logic [1:0] lt_i,
    input logic g_tv_i, input logic q0_v_i, input logic q4_v_i, input logic act_we_i,
    input logic [3:0] lay_i, input logic cp_v_i, input logic feat_we_i, input logic la_v_i,
    input logic [3:0] ws_i, input logic ra_v_i, input logic prm_we_i, input logic go_i, input logic eng_ready_i,
    // the baseline S: lane 1 of the requantisation, the sign gate (both 0 in R6b)
    input logic r0_v_i, input logic r4_v_i, input logic act_we1_i, input logic q1_v_i, input logic q1_g_i,
    input logic r1_v_i, input logic r1_g_i,
    // B1 (FUSE1): the fused segment's gather sources, the line-buffer fill, the fusion-vector writes (0 otherwise)
    input logic fz_i, input logic g_pw_i, input logic f_rd_i, input logic f1_v_i, input logic fv_we0_i, input logic fv_we1_i,
    // DWU (SEQ_DWU): passes on the unit, chunks multiplied and their active lanes, store reads (0 otherwise)
    input logic dwu_go_i, input logic dwu_c_i, input logic [3:0] dwu_n_i, input logic dwu_rd_i
);
  longint unsigned ws_cyc[16];
  longint unsigned g_lt[4], g_lt_tv[4];
  longint unsigned run_cyc = 0, q0 = 0, q4 = 0, act_w = 0, pool_up = 0, cp = 0, feat_w = 0, la = 0, ra = 0, prm = 0, passes = 0;
  longint unsigned r0 = 0, mults = 0, gated = 0;
  longint unsigned g_lb = 0, g_fv = 0, f_rd = 0, lb_w = 0, fv_w = 0;
  longint unsigned du_go = 0, du_c = 0, du_mac = 0, du_rd = 0;
  always_ff @(posedge clk_i) begin
    ws_cyc[ws_i] <= ws_cyc[ws_i] + 1;
    if (run_i) run_cyc <= run_cyc + 1;
    if (g_req_i) begin
      g_lt[lt_i] <= g_lt[lt_i] + 1;
      if (g_tv_i) g_lt_tv[lt_i] <= g_lt_tv[lt_i] + 1;
    end
    q0 <= q0 + longint'(q0_v_i) + longint'(r0_v_i);                    // requantisations, both lanes
    q4 <= q4 + longint'(q4_v_i) + longint'(r4_v_i);
    act_w <= act_w + longint'(act_we_i) + longint'(act_we1_i);
    if (lay_i == 4'd8) pool_up <= pool_up + longint'(q4_v_i) + longint'(r4_v_i);
    if (r0_v_i) r0 <= r0 + 1;
    mults <= mults + longint'(q1_v_i && !q1_g_i) + longint'(r1_v_i && !r1_g_i);   // multiplies executed
    gated <= gated + longint'(q1_v_i && q1_g_i) + longint'(r1_v_i && r1_g_i);
    if (cp_v_i) cp <= cp + 1;
    if (feat_we_i) feat_w <= feat_w + 1;
    if (la_v_i) la <= la + 1;
    if (ra_v_i) ra <= ra + 1;
    if (prm_we_i) prm <= prm + 1;
    if (go_i && eng_ready_i) passes <= passes + 1;
    if (g_req_i && fz_i && !g_pw_i && g_tv_i) g_lb <= g_lb + 1;     // depthwise taps from the line buffer
    if (g_req_i && fz_i && g_pw_i) g_fv <= g_fv + 1;                 // pointwise chunks from the fusion vector
    if (f_rd_i) f_rd <= f_rd + 1;                                    // fill: ACT word reads
    if (f1_v_i) lb_w <= lb_w + 1;                                    // fill: line-buffer word writes
    fv_w <= fv_w + longint'(fv_we0_i) + longint'(fv_we1_i);           // fusion-vector byte writes
    if (dwu_go_i) du_go <= du_go + 1;                                // DWU passes
    if (dwu_c_i) begin                                               // DWU: chunks, and MACs = their active lanes
      du_c   <= du_c + 1;
      du_mac <= du_mac + longint'(dwu_n_i);
    end
    if (dwu_rd_i) du_rd <= du_rd + 1;                                // DWU: store reads (= weight register words written)
  end
  final begin
    for (int i = 0; i < 16; i++) if (ws_cyc[i] != 0) $display("EC seq ws%0d %0d", i, ws_cyc[i]);
    for (int i = 0; i < 4; i++) begin
      $display("EC seq gather_lt%0d %0d", i, g_lt[i]);
      $display("EC seq gather_tv_lt%0d %0d", i, g_lt_tv[i]);
    end
    $display("EC seq run_cycles %0d", run_cyc);
    $display("EC seq requant %0d", q0);
    $display("EC seq writeback %0d", q4);
    $display("EC seq act_writes %0d", act_w);
    $display("EC seq pool_updates %0d", pool_up);
    $display("EC seq lraw_ring_writes %0d", cp);
    $display("EC seq feat_writes %0d", feat_w);
    $display("EC seq lraw_ring_reads %0d", la);
    $display("EC seq lmq_dct_requant %0d", ra);
    $display("EC seq passes %0d", passes);
    if (r0 != 0 || gated != 0) begin                                   // only with the baseline S options
      $display("EC seq requant_lane1 %0d", r0);
      $display("EC seq requant_mults %0d", mults);
      $display("EC seq requant_gated %0d", gated);
    end
    if (f_rd != 0) begin                                               // only with B1
      $display("EC seq b1_gather_lb %0d", g_lb);
      $display("EC seq b1_gather_fv %0d", g_fv);
      $display("EC seq b1_fill_act_reads %0d", f_rd);
      $display("EC seq b1_lb_writes %0d", lb_w);
      $display("EC seq b1_fv_byte_writes %0d", fv_w);
    end
    if (du_go != 0) begin                                              // only with the DWU
      $display("EC seq dwu_passes %0d", du_go);
      $display("EC seq dwu_chunks %0d", du_c);
      $display("EC seq dwu_macs %0d", du_mac);
      $display("EC seq dwu_store_reads %0d", du_rd);
    end
  end
endmodule

module ec_fe (
    input logic clk_i, input logic [4:0] state_i, input logic sh_issue_i, input logic sh_zero_i,
    input logic s1_issue_i, input logic t2_v_i, input logic g_v_i, input logic [5:0] mph_i,
    input logic start_i
);
  longint unsigned st[32];
  longint unsigned samp = 0, s1 = 0, bbuf_w = 0, gv = 0, mag = 0, start = 0;
  always_ff @(posedge clk_i) begin
    st[state_i] <= st[state_i] + 1;
    if (sh_issue_i && !sh_zero_i) samp <= samp + 1;
    if (s1_issue_i) s1 <= s1 + 1;
    if (t2_v_i) bbuf_w <= bbuf_w + 1;
    if (g_v_i) gv <= gv + 1;
    if (state_i == 5'd11 && mph_i == 6'd24) mag <= mag + 1;     // S_MAG: results
    if (start_i) start <= start + 1;
  end
  final begin
    for (int i = 0; i < 32; i++) if (st[i] != 0) $display("EC fe st%0d %0d", i, st[i]);
    $display("EC fe samples %0d", samp);
    $display("EC fe twiddle_scatter %0d", s1);
    $display("EC fe bbuf_writes %0d", bbuf_w);
    $display("EC fe gather_reads %0d", gv);
    $display("EC fe mag_results %0d", mag);
    $display("EC fe starts %0d", start);
  end
endmodule

module ec_ded (
    input logic clk_i, input logic [2:0] state_i, input logic we_i, input logic rd_v_i, input logic sh_issue_i,
    input logic [4:0] mph_i, input logic start_i
);
  longint unsigned st[8];
  longint unsigned w = 0, r = 0, samp = 0, mph21 = 0, start = 0;
  always_ff @(posedge clk_i) begin
    st[state_i] <= st[state_i] + 1;
    if (we_i) w <= w + 1;
    if (rd_v_i) r <= r + 1;
    if (sh_issue_i) samp <= samp + 1;
    if (state_i == 3'd5 && mph_i == 5'd21) mph21 <= mph21 + 1;   // S_MAG: one bin's mel update
    if (start_i) start <= start + 1;
  end
  final begin
    for (int i = 0; i < 8; i++) if (st[i] != 0) $display("EC ded st%0d %0d", i, st[i]);
    $display("EC ded fmem_writes %0d", w);
    $display("EC ded fmem_reads_fft %0d", r);
    $display("EC ded window_products %0d", samp);
    $display("EC ded mag_results %0d", mph21);
    $display("EC ded starts %0d", start);
  end
endmodule

module ec_endpoint (input logic clk_i, input logic ring_we_i, input logic aud_seq_go_i, input logic aud_fe_go_i, input logic aud_en_i);
  longint unsigned ring_w = 0, seq_go = 0, fe_go = 0, cyc = 0;
  always_ff @(posedge clk_i) begin
    if (ring_we_i) ring_w <= ring_w + 1;
    if (aud_seq_go_i) seq_go <= seq_go + 1;
    if (aud_fe_go_i) fe_go <= fe_go + 1;
    if (aud_en_i) cyc <= cyc + 1;
  end
  final begin
    $display("EC ep ring_writes %0d", ring_w);
    $display("EC ep seq_starts %0d", seq_go);
    $display("EC ep fe_starts %0d", fe_go);
    $display("EC ep enabled_cycles %0d", cyc);
  end
endmodule

// HopCIM-AP (docs/HOPCIM_AP_GATES.md, AP2): each power domain's on-cycles and wakes (only while AP_CTRL[1] = 1),
// launches, skips, cim_audio's clock-enabled cycles, and a record of every run for sim/ap2_check.py:
//   APFE  <request> <start> <done> <domains>                           a front-end run (cycle numbers)
//   APSEQ <request> <start> <window path end> <network start> <done> <launched> <skipped> <cpu> <domains>   a sequencer run
// (<domains>: AP_CTRL[1] at the start)
//   APHOP <hop> <first busy cycle> <last busy cycle + 1>              a live hop (cim_audio leaves HC_IDLE .. returns)
// A request is the first cycle in which the hop controller or a pending CPU go asks for the unit (with AP_CTRL[1] = 0
// the unit then starts in the same cycle). Network start 0: no network in the run.
module ec_ap (
    input logic clk_i, input logic dom_en_i, input logic [3:0] d_on_i, input logic fe_req_i, input logic seq_req_i,
    input logic fe_start_i, input logic fe_done_i, input logic seq_start_i, input logic seq_cpu_i, input logic seq_done_i,
    input logic wp_fin_i, input logic net_start_i, input logic skip_i, input logic pend_set_i, input logic nskip_inc_i,
    input logic ce_i, input logic en_i, input logic hc_busy_i, input logic [31:0] nhop_i
);
  longint unsigned cyc = 0, on_cyc[4] = '{0, 0, 0, 0}, wakes[4] = '{0, 0, 0, 0}, launches = 0, skips = 0, ce = 0, en_cyc = 0;
  longint unsigned fe_rq = 0, fe_st = 0, sq_rq = 0, sq_st = 0, sq_wp = 0, sq_ns = 0, hop_t0 = 0;
  logic [3:0] on_q = 4'd0;
  logic fe_rq_q = 1'b0, sq_rq_q = 1'b0, hc_q = 1'b0, sq_cpu = 1'b0, fe_dom = 1'b0, sq_dom = 1'b0;
  always_ff @(posedge clk_i) begin
    cyc <= cyc + 1;
    for (int d = 0; d < 4; d++) begin
      if (dom_en_i && d_on_i[d]) on_cyc[d] <= on_cyc[d] + 1;
      if (dom_en_i && d_on_i[d] && !on_q[d]) wakes[d] <= wakes[d] + 1;
    end
    on_q <= dom_en_i ? d_on_i : 4'd0;
    if (pend_set_i) launches <= launches + 1;
    if (nskip_inc_i) skips <= skips + 1;
    if (ce_i && en_i) ce <= ce + 1;
    if (en_i) en_cyc <= en_cyc + 1;
    fe_rq_q <= fe_req_i;
    sq_rq_q <= seq_req_i;
    if (fe_req_i && !fe_rq_q) fe_rq <= cyc;
    if (seq_req_i && !sq_rq_q) sq_rq <= cyc;
    if (fe_start_i) begin fe_st <= cyc; fe_dom <= dom_en_i; end
    if (fe_done_i) $display("APFE %0d %0d %0d %0d", fe_rq, fe_st, cyc, fe_dom);
    if (seq_start_i) begin
      sq_st <= cyc; sq_wp <= 0; sq_ns <= 0; sq_cpu <= seq_cpu_i; sq_dom <= dom_en_i;
    end
    if (wp_fin_i) sq_wp <= cyc;
    if (net_start_i) sq_ns <= cyc;
    if (seq_done_i) $display("APSEQ %0d %0d %0d %0d %0d %0d %0d %0d %0d", sq_rq, sq_st, sq_wp, sq_ns, cyc, sq_ns != 0, skip_i, sq_cpu, sq_dom);
    hc_q <= hc_busy_i;
    if (hc_busy_i && !hc_q) hop_t0 <= cyc;
    if (!hc_busy_i && hc_q) $display("APHOP %0d %0d %0d", nhop_i - 1, hop_t0, cyc);
  end
  final begin
    string nm [4] = '{"fe", "cim", "seq", "act_dwu"};
    for (int d = 0; d < 4; d++) begin
      $display("EC ap on_%s %0d", nm[d], on_cyc[d]);
      $display("EC ap wakes_%s %0d", nm[d], wakes[d]);
    end
    $display("EC ap launches %0d", launches);
    $display("EC ap skips %0d", skips);
    $display("EC ap ce_cycles %0d", ce);
    $display("EC ap enabled_cycles %0d", en_cyc);
  end
endmodule

bind cim_engine ec_engine #(.TW(TW)) u_ec (.clk_i(clk_i), .start_i(start_i), .ready_i(ready_o), .tile_i(tile_i),
    .xbits_i(xbits_i), .xw_we_i(xw_we_i), .xw_mask_i(xw_mask_i), .x_we_i(x_we_i), .w_we_i(w_we_i));
bind cim_seq ec_seq u_ec (.clk_i(clk_i), .run_i(run), .g_req_i(g_req), .lt_i(2'(lt)), .g_tv_i(g_tv), .q0_v_i(q0_v),
    .q4_v_i(q4_v), .act_we_i(act_we), .lay_i(lay), .cp_v_i(cp_v), .feat_we_i(feat_we), .la_v_i(la_v), .ws_i(4'(ws)),
    .ra_v_i(ra_v), .prm_we_i(prm_we_i), .go_i(go_o), .eng_ready_i(eng_ready_i), .r0_v_i(r0_v), .r4_v_i(r4_v),
    .act_we1_i(act_we1), .q1_v_i(q1_v), .q1_g_i(q1_g), .r1_v_i(r1_v), .r1_g_i(r1_g),
    .fz_i(fz), .g_pw_i(g_pw), .f_rd_i(f_on && f_free), .f1_v_i(f1_v), .fv_we0_i(fv_we0), .fv_we1_i(fv_we1),
    .dwu_go_i(issue && du), .dwu_c_i(dwu_c), .dwu_n_i(g1_n), .dwu_rd_i(dwu_rd));
bind cim_fe ec_fe u_ec (.clk_i(clk_i), .state_i(5'(state)), .sh_issue_i(sh_issue), .sh_zero_i(sh_zero),
    .s1_issue_i(s1_issue), .t2_v_i(t2_v), .g_v_i(g_v), .mph_i(mph), .start_i(start_i));
bind mfcc_ded ec_ded u_ec (.clk_i(clk_i), .state_i(3'(state)), .we_i(we), .rd_v_i(rd_v), .sh_issue_i(sh_issue),
    .mph_i(mph), .start_i(start_i));
bind cim_endpoint ec_endpoint u_ec (.clk_i(clk_i), .ring_we_i(ring_we), .aud_seq_go_i(aud_seq_go), .aud_fe_go_i(aud_fe_go), .aud_en_i(aud_en));
bind cim_endpoint ec_ap u_ec_ap (.clk_i(clk_i), .dom_en_i(dom_en), .d_on_i(d_on), .fe_req_i(d_req[0]), .seq_req_i(d_req[2]),
    .fe_start_i((gnt && fe_go && !aud_en) || aud_fe_go), .fe_done_i(fe_done),
    .seq_start_i((gnt && seq_go && !aud_en) || aud_seq_go), .seq_cpu_i(!aud_seq_go), .seq_done_i(seq_done),
    .wp_fin_i(i_seq.wp_fin), .net_start_i(i_seq.net_start), .skip_i(seq_ap_skip),
    .pend_set_i(i_audio.seq_done_i && (i_audio.hc == 3'd4) && i_audio.hc_full && i_audio.net_i && !(seq_ap_skip && SEQ_AP)),
    .nskip_inc_i(i_audio.seq_done_i && (i_audio.hc == 3'd4) && i_audio.hc_full && i_audio.net_i && seq_ap_skip && SEQ_AP),
    .ce_i(i_audio.ce), .en_i(aud_en), .hc_busy_i(i_audio.hc != 3'd0), .nhop_i(aud_nhop));

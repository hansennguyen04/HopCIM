// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// Gate Q7 of docs/FORMAL_SEQ_PLAN.md: the statements of the proof (formal/seq_check.sv) bound to the sequencer in the existing benches, which stay as they are. Simulation only, built with SIM
// defined. It drives nothing; at the end it prints how much it has looked at, so that "no alarm" cannot mean "nothing checked".
module seq_watch (
    input logic clk, rst_n, start, wp, wp_only, wp_frame, input logic [3:0] stop, input logic busy, done, err, all_rows, xw_we, xw_bank, go, xbank, input logic [5:0] xw_row,
    input logic lg_done, chg, issue, du, i_b, c_v, g1_b, g_req, input logic [3:0] g1_k, g1_g, g_g, input logic [6:0] g_p, input logic dl_v, wv_q, dwu_done, gb_q, input logic [3:0] wk_q, t_g,
    input logic [8:0] dl_word, input logic [6:0] t_p, input logic [71:0] st_cw, input logic [55:0] wsel, input logic signed [8:0] cx [7], input logic signed [19:0] dwu_res [7], input logic eng_done, q0_v, r0_v);
  // NOR version 2: the store holds (72,64) SECDED code words; the check reads the decoded word, which the unit receives
  logic [63:0] st_d;
  /* verilator lint_off PINCONNECTEMPTY */
  nor_secded_dec #(.K(64)) i_st_dec (.cw_i(st_cw), .d_o(st_d), .ce_o(), .ue_o());
  /* verilator lint_on PINCONNECTEMPTY */
  seq_check chk (.st_q(st_d[55:0]), .*);
  longint runs = 0, wpath = 0, cycles = 0, writes = 0, passes = 0, words = 0, sums = 0;
  always @(posedge clk) if (rst_n) begin
    runs <= runs + longint'(done); wpath <= wpath + longint'(lg_done); cycles <= cycles + longint'(busy); writes <= writes + longint'(xw_we); passes <= passes + longint'(go); words <= words + longint'(c_v);
    sums <= sums + longint'(dwu_done);
  end
  final $display("CHECKER: %0d runs, %0d of them with the window path, %0d cycles; %0d engine writes, %0d engine passes, %0d unit words, %0d unit passes: no alarm", runs, wpath, cycles, writes, passes, words, sums);
endmodule
bind cim_seq seq_watch u_watch (.clk(clk_i), .rst_n(rst_ni), .start(start_i), .wp(wp_i), .wp_only(wp_only_i), .wp_frame(wp_frame_i), .stop(stop_i), .busy(busy_o), .done(done_o), .err(err_o),
    .all_rows(wp_all_o), .xw_we(xw_we_o), .xw_bank(xw_bank_o), .go(go_o), .xbank(xbank_o), .xw_row(xw_row_o), .lg_done(lg_done), .chg(lmx_chg), .issue(issue), .du(du), .i_b(i_b), .c_v(g_dwu.c_v),
    .g1_b(g1_b), .g_req(g_req), .g1_k(g1_k), .g1_g(g1_g), .g_g(g_g), .g_p(g_p), .dl_v(g_dwu.dl_v), .wv_q(g_dwu.wv_q), .dwu_done(dwu_done), .gb_q(g_dwu.gb_q), .wk_q(g_dwu.wk_q),
    .t_g(t_pop.cg0), .dl_word(g_dwu.dl_word), .t_p(t_pop.p),
    .st_cw(g_dwu.i_dws.g_arr[0].i_arr.mem[g_dwu.dl_word]), .wsel(g_dwu.wsel), .cx(g_dwu.cx), .dwu_res(dwu_res), .eng_done(eng_done_i), .q0_v(q0_v), .r0_v(r0_v));

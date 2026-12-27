// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// Bench of a layer sequencer gseq_x beside the CIM engine, with no system around it (docs/SEQ_SPEC.md).
// NOR-flash branch: a copy of tb/indep/tb_gseq_x.sv, which stays untouched. Only the weight loading changes (docs/nor/NOR_RESULTS.md,
// deviation 11): each word waits for w_rdy (a program takes about 46 cycles), and a tile is erased before its stored rows are
// written back, because a program can only clear bits. Every run, count and check is the original's.
//   +W=<dir>   a test world: size, tiles, params, act, desc, cases, mask, exp (.hex), written by model/gseq_sweep.py
//   +CYC=<f>   writes one line per run: case, layers run, cycles from start_i high to busy_o low (no file without it)
// A case is a program of n records and an ACT image. It is run with 1, 2 .. n layers, each time from the same image; after a run of k layers
// everything layer k writes (padded channels included) is compared. Before a case the weight rows its layers do not fill are cleared
// (mask.hex), after it they are restored. The bench knows no predicted cycle count.
`timescale 1ns / 1ps

module tb_gseq_x;
  localparam int TILES = 512, TW = 9, XB = 24;
  logic clk = 1'b0, rst_n = 1'b0;
  always #5 clk = ~clk;

  logic              start = 0, busy, done, dsc_we = 0, prm_we = 0, act_we = 0, dbg_re = 0;
  logic [3:0]        nops = 0;
  logic [6:0]        dsc_addr = 0;
  logic [10:0]       prm_addr = 0;
  logic [1:0]        prm_field = 0;
  logic [13:0]       dbg_addr = 0;
  logic [31:0]       wdata = 0, dbg_rdata;
  logic              xw_we, xw_bank, go, accum, xbank, eng_ready, eng_done, w_we = 0;
  logic [5:0]        xw_row;
  logic [7:0]        xw_mask;
  logic [XB-1:0]     xw_data [8];
  logic [TW-1:0]     tile, w_tile = 0;
  logic [4:0]        xbits;
  logic [5:0]        w_row = 0;
  logic [1:0]        w_word = 0;
  logic              w_rdy, er = 0;
  logic [TW-1:0]     er_tile = 0;
  logic signed [47:0] res [16];

  gseq_x #(.TW(TW), .XB(XB)) dut (.clk_i(clk), .rst_ni(rst_n), .start_i(start), .nops_i(nops), .busy_o(busy), .done_o(done),
      .dsc_we_i(dsc_we), .dsc_addr_i(dsc_addr), .dsc_data_i(wdata), .prm_we_i(prm_we), .prm_addr_i(prm_addr), .prm_field_i(prm_field),
      .prm_data_i(wdata), .act_we_i(act_we), .act_re_i(dbg_re), .act_addr_i(dbg_addr), .act_wdata_i(wdata), .act_rdata_o(dbg_rdata),
      .xw_we_o(xw_we), .xw_bank_o(xw_bank), .xw_row_o(xw_row), .xw_mask_o(xw_mask), .xw_data_o(xw_data), .go_o(go), .tile_o(tile),
      .accum_o(accum), .xbank_o(xbank), .xbits_o(xbits), .eng_ready_i(eng_ready), .eng_done_i(eng_done), .res_i(res));
  cim_engine #(.TILES(TILES), .XB(XB)) eng (.clk_i(clk), .rst_ni(rst_n), .w_we_i(w_we), .w_tile_i(w_tile), .w_row_i(w_row), .w_word_i(w_word),
      .w_data_i(wdata), .w_rdy_o(w_rdy), .nor_er_i(er), .nor_er_all_i(1'b0), .nor_er_tile_i(er_tile), .nor_clr_i(1'b0),
      .nor_verr_o(), .nor_cnt_o(), .x_we_i(1'b0), .x_idx_i('0), .x_data_i('0), .xw_we_i(xw_we), .xw_bank_i(xw_bank), .xw_row_i(xw_row), .xw_mask_i(xw_mask),
      .xw_data_i(xw_data), .start_i(go), .tile_i(tile), .xbits_i(xbits), .accum_i(accum), .xbank_i(xbank), .ready_o(eng_ready), .done_o(eng_done),
      .busy_o(), .res_o(res));

  // the engine must not read a row group in the cycle it is rewritten, and a pass may only be started when the engine is ready
  int hazard = 0, early = 0;
  always @(posedge clk) if (rst_n) begin
    if (go && !eng_ready) early++;
    if (eng.v1 && xw_we)
      for (int l = 0; l < 8; l++) begin
        logic [5:0] r;
        r = xw_row + {3'd0, 3'(l) - xw_row[2:0]};
        if (xw_mask[l] && (xw_bank == eng.m1.bank) && (r[5:3] == eng.m1.grp)) hazard++;
      end
  end

  logic [31:0] size [7], tiles [TILES * 256], params [2048 * 3], act [20 * 12288], desc [16384 * 8], cases [16384 * 6], mask [1 << 20], exp [12000000];
  longint unsigned cyc = 0, t0;
  always @(posedge clk) cyc <= cyc + 1;
  int f = 0, values = 0, wrong = 0, badcases = 0, hung = 0, nodone = 0, seen;
  string d, cf;
  task automatic tick(); @(posedge clk); #1; endtask
  function automatic int bytes_of(input int r);              // bytes the layer of record r writes: positions x 16 C
    logic [31:0] w6, w7;
    w6 = desc[r * 8 + 6]; w7 = desc[r * 8 + 7];
    return 16 * int'(w6[6:1]) * (w6[25] ? (int'(w7[5:0]) + 1) * (int'(w7[11:6]) + 1) : 1);
  endfunction
  task automatic load_act(input int img);
    act_we = 1;
    for (int b = 0; b < 3; b++) for (int w = 0; w < 4096; w++) begin
      dbg_addr = {2'(b), 12'(w)}; wdata = act[img * 12288 + b * 4096 + w]; tick();
    end
    act_we = 0;
  endtask

  task automatic put(input int t, input int w, input logic [31:0] v);         // NOR: one program, taken when w_rdy
    while (!w_rdy) tick();
    w_we = 1; w_tile = TW'(t); w_row = 6'(w / 4); w_word = 2'(w % 4); wdata = v; tick();
    w_we = 0;
  endtask
  task automatic erase_tile(input int t);                                     // NOR: one tile back to all ones
    while (!w_rdy) tick();
    er = 1; er_tile = TW'(t); tick();
    er = 0;
  endtask
  task automatic weights(input int first, input int n, input bit clear);     // rows the program's layers leave unwritten: zero, or as stored
    for (int m = first; m < first + n; m++) begin                             // NOR: zero = program 0s; as stored = erase, then the whole tile
      if (!clear) erase_tile(int'(mask[m] >> 8));
      for (int w = clear ? 4 * int'(mask[m][7:0]) : 0; w < 256; w++) put(int'(mask[m] >> 8), w, clear ? 32'd0 : tiles[int'(mask[m] >> 8) * 256 + w]);
    end
    while (!w_rdy) tick();                                                    // NOR: the last program has ended before a run starts
  endtask

  initial begin
    if (!$value$plusargs("W=%s", d)) $fatal(1, "+W=<world directory>");
    if ($value$plusargs("CYC=%s", cf)) f = $fopen(cf, "w");
    $readmemh({d, "/size.hex"}, size);
    if (size[0] > 512 || size[1] > 2048 || size[2] > 20 || size[3] > 16384 || size[4] > 16384 || size[5] > 12000000 || size[6] > (1 << 20)) $fatal(1, "world too large");
    $readmemh({d, "/tiles.hex"}, tiles, 0, int'(size[0]) * 256 - 1);
    $readmemh({d, "/params.hex"}, params, 0, int'(size[1]) * 3 - 1);
    $readmemh({d, "/act.hex"}, act, 0, int'(size[2]) * 12288 - 1);
    $readmemh({d, "/desc.hex"}, desc, 0, int'(size[3]) * 8 - 1);
    $readmemh({d, "/cases.hex"}, cases, 0, int'(size[4]) * 6 - 1);
    if (size[6] != 0) $readmemh({d, "/mask.hex"}, mask, 0, int'(size[6]) - 1);
    $readmemh({d, "/exp.hex"}, exp, 0, int'(size[5]) - 1);
    repeat (4) tick(); rst_n = 1; repeat (4) tick();
    for (int t = 0; t < int'(size[0]); t++) for (int w = 0; w < 256; w++) put(t, w, tiles[t * 256 + w]);
    while (!w_rdy) tick();
    prm_we = 1;
    for (int e = 0; e < int'(size[1]); e++) for (int k = 0; k < 3; k++) begin prm_addr = 11'(e); prm_field = 2'(k); wdata = params[e * 3 + k]; tick(); end
    prm_we = 0;
    for (int c = 0; c < int'(size[4]) && hung == 0; c++) begin
      int n, rec, off, bad;
      n = int'(cases[c * 6]); rec = int'(cases[c * 6 + 1]); off = int'(cases[c * 6 + 3]); bad = 0;
      weights(int'(cases[c * 6 + 4]), int'(cases[c * 6 + 5]), 1'b1);
      dsc_we = 1;
      for (int w = 0; w < n * 8; w++) begin dsc_addr = 7'(w); wdata = desc[rec * 8 + w]; tick(); end
      dsc_we = 0;
      for (int k = 1; k <= n && hung == 0; k++) begin
        load_act(int'(cases[c * 6 + 2]));
        start = 1; nops = 4'(k); t0 = cyc; seen = 0; tick(); start = 0;
        while (busy && hung == 0) begin if (done) seen++; tick(); if (cyc - t0 > 5000000) hung = 1; end
        if (f != 0) $fdisplay(f, "%0d %0d %0d", c, k, cyc - t0);
        repeat (2) begin if (done) seen++; tick(); end
        if (seen != 1) nodone++;
        dbg_re = 1;
        for (int w = 0; w < bytes_of(rec + k - 1) / 4; w++) begin
          dbg_addr = {desc[(rec + k - 1) * 8][11:10], 12'(w)}; tick();
          values += 4;
          for (int b = 0; b < 4; b++) if (dbg_rdata[8*b +: 8] !== exp[off][8*b +: 8]) bad++;
          off++;
        end
        dbg_re = 0;
      end
      weights(int'(cases[c * 6 + 4]), int'(cases[c * 6 + 5]), 1'b0);
      wrong += bad;
      if (bad != 0) begin badcases++; if (badcases <= 20) $display("case %0d (%0d layers): %0d bytes wrong", c, n, bad); end
    end
    if (f != 0) $fclose(f);
    $display("%0d programs, %0d bytes compared: %0d wrong in %0d programs; %0d hung, %0d runs without exactly one done, %0d starts while the engine was not ready, %0d rewrite hazards",
             size[4], values, wrong, badcases, hung, nodone, early, hazard);
    if (wrong + hung + nodone + early + hazard == 0) $display("PASS"); else $display("FAIL");
    $finish;
  end
endmodule

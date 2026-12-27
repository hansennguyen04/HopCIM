// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// Unit bench of rtl/nor_flash.sv, version 2 (docs/nor/NOR2_GATES.md, gate V2 (a)-(g)). Run by sim/run_nor_unit.sh with
// the plusargs listed there and +NOR_FAIL_OK (verify failures are expected for the weak and stuck cells).
// Instances:
//   p0-p4      nor_pim_array (16-bit words, 64 deep, P = 3): (L, I) = (1,1), (2,1), (3,1), (4,1), (2,2): (b) bursts of
//              1..16, consecutive addresses, rd_last with the last word only, back-to-back bursts, write timing
//   f0-f3 ID 30-33  nor_flash, 4 arrays of 256-bit pages, 64 deep, at (clock, read) = (244.141 ns, 200 ns),
//              (244.141, 300), (195.313, 300), (65.104, 200): (a) latency, (b) bursts, (c) overwrite and busy
//              2L + P + 2, (d) start state and erase read 0; f0 also (f) ECC, every single and double error of the
//              266-bit page, and (g) retention over power-off (with +define+NOR_VOLATILE, the control, it must fail)
//   f4-f6 ID 34-36  weak cell (fault mode 3) needing 2, 4, 5 program loops: (e)
//   f7    ID 37     transient flip on the next 2 reads of one page (mode 2): corrected, CE = 2
//   f8    ID 38     one bit lost at power-on (mode 4): corrected, CE = 1
//   f9    ID 39     two bits lost at power-on (mode 4): UE = 1, flagged
//   f10   ID 40     a cell stuck at 0 (mode 1): its program fails verify (sticky error); reads are corrected
//   g0    ID 50     nor_flash, 1 array of 64-bit words (the depthwise store's shape): (c), (d), (f) every single and
//              double error of the 72-bit word
// A monitor per flash instance checks every sensed word: its cycle (request + L + j), its page and its data against a
// model of the arrays (with ECC the data must be exact unless the read is a planned double error).
`timescale 1ns / 1ps

module tb_nor_flash;
  localparam int NF = 11, NSUB = 4, W = 256, DEPTH = 64, SECTOR = 8, AW = 6;
  localparam int unsigned CLK [NF] = '{244141, 244141, 195313, 65104, 244141, 244141, 244141, 244141, 244141, 244141, 244141};
  localparam int unsigned RDN [NF] = '{200, 300, 300, 200, 200, 200, 200, 200, 200, 200, 200};
  localparam int LEXP [4] = '{1, 2, 2, 4};             // the gate's latencies for f0-f3
  localparam int PEXP [4] = '{9, 9, 11, 31};           // write latency 2 us in cycles

  function automatic int cyc_of(int unsigned ns, int unsigned clk_ps);
    longint unsigned c;
    c = (64'(ns) * 1000 + 64'(clk_ps) - 1) / 64'(clk_ps);
    return (c < 1) ? 1 : int'(c);
  endfunction

  logic clk = 1'b0, rst_n = 1'b0;
  always #5 clk = ~clk;
  longint cyc = 0;
  task automatic tick(); @(posedge clk); cyc++; #1; endtask

  int errors = 0, checks = 0, mon_err = 0;
  task automatic chk(bit ok, string what);
    checks++;
    if (!ok) begin errors++; $display("FAIL: %s", what); end
    else $display("ok:   %s", what);
  endtask

  // ------------------------------------------------------------------ 256-bit flash instances
  logic          rd_en [NF], pg_req [NF], er_req [NF], er_all [NF], clr [NF], go [NF];
  logic [AW-1:0] rd_addr [NF], pg_addr [NF], er_addr [NF];
  logic [4:0]    rd_len [NF];
  logic [1:0]    pg_sub [NF];
  logic [2:0]    pg_word [NF];
  logic [31:0]   pg_data [NF];
  logic [W-1:0]  rd_data [NF][NSUB];
  logic          rd_valid [NF], rdy [NF], active [NF], verr [NF], ce [NF], ue [NF];
  logic [AW-1:0] rd_page [NF];
  logic [31:0]   ncnt [NF][7];
  logic [W-1:0]  model [NF][NSUB][DEPTH];
  bit            allow_bad [NF];                    // a planned double error: wrong data is allowed (it is flagged UE)
  int            mism [NF];                         // data mismatches seen by the monitor

  for (genvar k = 0; k < NF; k++) begin : g_f
    localparam int L = cyc_of(RDN[k], CLK[k]);
    nor_flash #(.NSUB(NSUB), .W(W), .DEPTH(DEPTH), .SECTOR(SECTOR), .CLK_PS(CLK[k]), .READ_NS(RDN[k]), .ID(30 + k)) u (
        .clk_i(clk), .rst_ni(rst_n), .rd_en_i(rd_en[k]), .rd_addr_i(rd_addr[k]), .rd_len_i(rd_len[k]),
        .rd_data_o(rd_data[k]), .rd_valid_o(rd_valid[k]), .rd_page_o(rd_page[k]), .go_i(go[k]), .pg_req_i(pg_req[k]),
        .pg_sub_i(pg_sub[k]), .pg_word_i(pg_word[k]), .pg_addr_i(pg_addr[k]), .pg_data_i(pg_data[k]),
        .er_req_i(er_req[k]), .er_all_i(er_all[k]), .er_addr_i(er_addr[k]), .clr_i(clr[k]), .rdy_o(rdy[k]),
        .active_o(active[k]), .verr_o(verr[k]), .ce_o(ce[k]), .ue_o(ue[k]), .n_cnt_o(ncnt[k]));
    // monitor: every sensed word comes at request + L + j, from page start + j, with the model's data
    longint et [$];
    int     ea [$];
    always @(negedge clk) begin
      if (rd_en[k])
        for (int j = 0; j < ((rd_len[k] == 0) ? 1 : ((rd_len[k] > 16) ? 16 : int'(rd_len[k]))); j++) begin
          et.push_back(cyc + L + j);
          ea.push_back((int'(rd_addr[k]) + j) % DEPTH);
        end
      if (rd_valid[k]) begin
        if (et.size() == 0) begin
          mon_err++; if (mon_err < 20) $display("FAIL: monitor f%0d: a word nobody asked for at cycle %0d", k, cyc);
        end else begin
          longint t; int a;
          t = et.pop_front(); a = ea.pop_front();
          if ((t != cyc) || (int'(rd_page[k]) != a)) begin
            mon_err++;
            if (mon_err < 20) $display("FAIL: monitor f%0d: page %0d at cycle %0d, expected page %0d at %0d", k, rd_page[k], cyc, a, t);
          end
          for (int s = 0; s < NSUB; s++)
            if (rd_data[k][s] != model[k][s][a]) begin
              mism[k]++;
              if (!allow_bad[k]) begin
                mon_err++;
                if (mon_err < 20) $display("FAIL: monitor f%0d: array %0d page %0d data differs at cycle %0d", k, s, a, cyc);
              end
            end
        end
      end
      if ((et.size() != 0) && (et[0] < cyc)) begin
        mon_err++; if (mon_err < 20) $display("FAIL: monitor f%0d: word of page %0d missed (due %0d)", k, ea[0], et[0]);
        void'(et.pop_front()); void'(ea.pop_front());
      end
    end
  end

  // sense a burst; returns in the cycle the last word is delivered (a back-to-back request may be made there)
  task automatic rd_b2b(int k, int a, int len);
    int L;
    L = cyc_of(RDN[k], CLK[k]);
    while (active[k] || !rdy[k]) tick();
    rd_en[k] = 1'b1; rd_addr[k] = AW'(a); rd_len[k] = 5'(len);
    tick();
    rd_en[k] = 1'b0;
    repeat (L + len - 2) tick();
  endtask
  task automatic rd(int k, int a, int len);
    rd_b2b(k, a, len);
    tick();
  endtask
  task automatic rd_all(int k);                     // every page, bursts of 16
    for (int a = 0; a < DEPTH; a += 16) rd(k, a, 16);
  endtask

  // program one 32-bit word; returns the cycles rdy was low
  task automatic prog(int k, int sub, int a, int word, logic [31:0] data, output int busy);
    while (!rdy[k]) tick();
    pg_req[k] = 1'b1; pg_sub[k] = 2'(sub); pg_addr[k] = AW'(a); pg_word[k] = 3'(word); pg_data[k] = data;
    model[k][sub][a][32 * word +: 32] = data;
    tick();
    pg_req[k] = 1'b0;
    busy = 0;
    while (!rdy[k]) begin busy++; tick(); end
  endtask
  task automatic erase(int k, int a, bit all, output int busy);
    while (!rdy[k]) tick();
    er_req[k] = 1'b1; er_addr[k] = AW'(a); er_all[k] = all;
    for (int s = 0; s < NSUB; s++)
      for (int p = 0; p < DEPTH; p++)
        if (all || (p / SECTOR == a / SECTOR)) model[k][s][p] = '0;
    tick();
    er_req[k] = 1'b0;
    busy = 0;
    while (!rdy[k]) begin busy++; tick(); end
  endtask

  // ------------------------------------------------------------------ 64-bit flash instance (the store's shape)
  logic          h_rd_en = 1'b0, h_pg_req = 1'b0, h_clr = 1'b0;
  logic [AW-1:0] h_rd_addr = '0, h_pg_addr = '0;
  logic          h_pg_word = 1'b0;
  logic [31:0]   h_pg_data = '0;
  logic [63:0]   h_rd_data [1];
  logic          h_valid, h_rdy, h_verr, h_ce, h_ue;
  logic [AW-1:0] h_page;
  logic [31:0]   h_cnt [7];
  logic [63:0]   h_model [DEPTH];
  bit            h_allow = 1'b0;
  int            h_mism = 0;
  /* verilator lint_off PINCONNECTEMPTY */
  nor_flash #(.NSUB(1), .W(64), .DEPTH(DEPTH), .SECTOR(DEPTH), .ID(50)) g0 (
      .clk_i(clk), .rst_ni(rst_n), .rd_en_i(h_rd_en), .rd_addr_i(h_rd_addr), .rd_len_i(5'd1), .rd_data_o(h_rd_data),
      .rd_valid_o(h_valid), .rd_page_o(h_page), .go_i(1'b1), .pg_req_i(h_pg_req), .pg_sub_i(1'b0),
      .pg_word_i(h_pg_word), .pg_addr_i(h_pg_addr), .pg_data_i(h_pg_data), .er_req_i(1'b0), .er_all_i(1'b0),
      .er_addr_i('0), .clr_i(h_clr), .rdy_o(h_rdy), .active_o(), .verr_o(h_verr), .ce_o(h_ce), .ue_o(h_ue),
      .n_cnt_o(h_cnt));
  /* verilator lint_on PINCONNECTEMPTY */
  longint h_et [$];
  int     h_ea [$];
  always @(negedge clk) begin
    if (h_rd_en) begin h_et.push_back(cyc + 1); h_ea.push_back(int'(h_rd_addr)); end
    if (h_valid) begin
      if (h_et.size() == 0) begin mon_err++; $display("FAIL: monitor g0: a word nobody asked for"); end
      else begin
        longint t; int a;
        t = h_et.pop_front(); a = h_ea.pop_front();
        if ((t != cyc) || (int'(h_page) != a)) begin mon_err++; if (mon_err < 20) $display("FAIL: monitor g0: timing or page"); end
        if (h_rd_data[0] != h_model[a]) begin
          h_mism++;
          if (!h_allow) begin mon_err++; if (mon_err < 20) $display("FAIL: monitor g0: word %0d data differs", a); end
        end
      end
    end
  end
  task automatic h_rd(int a);
    while (!h_rdy) tick();
    h_rd_en = 1'b1; h_rd_addr = AW'(a);
    tick();
    h_rd_en = 1'b0;
    tick();
  endtask
  task automatic h_prog(int a, int half, logic [31:0] data, output int busy);
    while (!h_rdy) tick();
    h_pg_req = 1'b1; h_pg_addr = AW'(a); h_pg_word = half[0]; h_pg_data = data;
    h_model[a][32 * half +: 32] = data;
    tick();
    h_pg_req = 1'b0;
    busy = 0;
    while (!h_rdy) begin busy++; tick(); end
  endtask

  // ------------------------------------------------------------------ nor_pim_array instances
  localparam int NP = 5, PDW = 16;
  localparam int PLAT [NP] = '{1, 2, 3, 4, 2};
  localparam int PIVL [NP] = '{1, 1, 1, 1, 2};
  localparam int PPRG = 3;
  logic           p_rd [NP], p_wr [NP];
  logic [AW-1:0]  p_ra [NP], p_wa [NP], p_addr [NP];
  logic [4:0]     p_len [NP];
  logic [PDW-1:0] p_wd [NP], p_q [NP];
  logic           p_v [NP], p_last [NP], p_busy [NP], p_more [NP], p_cm [NP], p_dn [NP], p_wbusy [NP];
  logic [PDW-1:0] p_model [NP][DEPTH];
  for (genvar k = 0; k < NP; k++) begin : g_p
    nor_pim_array #(.ADDR_W(AW), .DATA_W(PDW), .DEPTH(DEPTH), .LAT(PLAT[k]), .IVL(PIVL[k]), .PRG(PPRG)) u (
        .clk_i(clk), .rst_ni(rst_n), .rd_en_i(p_rd[k]), .rd_addr_i(p_ra[k]), .rd_len_i(p_len[k]), .rd_data_o(p_q[k]),
        .rd_addr_o(p_addr[k]), .rd_valid_o(p_v[k]), .rd_last_o(p_last[k]), .rd_busy_o(p_busy[k]),
        .rd_more_o(p_more[k]), .wr_en_i(p_wr[k]), .wr_addr_i(p_wa[k]), .wr_data_i(p_wd[k]), .wr_commit_o(p_cm[k]),
        .wr_done_o(p_dn[k]), .wr_busy_o(p_wbusy[k]), .clr_i(1'b0), .clr_addr_i('0));
    longint et [$];
    int     ea [$];
    bit     el [$];
    always @(negedge clk) begin
      if (p_rd[k]) begin
        int n;
        n = (p_len[k] == 0) ? 1 : ((p_len[k] > 16) ? 16 : int'(p_len[k]));
        for (int j = 0; j < n; j++) begin
          et.push_back(cyc + PLAT[k] + j * PIVL[k]);
          ea.push_back((int'(p_ra[k]) + j) % DEPTH);
          el.push_back(j == n - 1);
        end
      end
      if (p_v[k]) begin
        if (et.size() == 0) begin mon_err++; $display("FAIL: monitor p%0d: a word nobody asked for", k); end
        else begin
          longint t; int a; bit l;
          t = et.pop_front(); a = ea.pop_front(); l = el.pop_front();
          if ((t != cyc) || (int'(p_addr[k]) != a) || (p_last[k] != l) || (p_q[k] != p_model[k][a])) begin
            mon_err++;
            if (mon_err < 20)
              $display("FAIL: monitor p%0d: word of %0d at cycle %0d (expected %0d at %0d), last %0d (expected %0d), data %h (%h)",
                       k, p_addr[k], cyc, a, t, p_last[k], l, p_q[k], p_model[k][a]);
          end
        end
      end else if (p_last[k]) begin mon_err++; $display("FAIL: monitor p%0d: rd_last without a word", k); end
      if ((et.size() != 0) && (et[0] < cyc)) begin
        mon_err++; if (mon_err < 20) $display("FAIL: monitor p%0d: word missed", k);
        void'(et.pop_front()); void'(ea.pop_front()); void'(el.pop_front());
      end
    end
  end
  // a burst; returns in the cycle its last word is delivered
  task automatic p_burst(int k, int a, int len);
    p_rd[k] = 1'b1; p_ra[k] = AW'(a); p_len[k] = 5'(len);
    tick();
    p_rd[k] = 1'b0;
    repeat (PLAT[k] + (len - 1) * PIVL[k] - 1) tick();
  endtask

  // ------------------------------------------------------------------ the tests
  initial begin
    int b, b1;
    int unsigned c0, c1, u0, v0;
    for (int k = 0; k < NF; k++) begin
      rd_en[k] = 0; pg_req[k] = 0; er_req[k] = 0; er_all[k] = 0; clr[k] = 0; go[k] = 1; rd_addr[k] = 0; rd_len[k] = 1;
      pg_addr[k] = 0; er_addr[k] = 0; pg_sub[k] = 0; pg_word[k] = 0; pg_data[k] = 0; allow_bad[k] = 0; mism[k] = 0;
      for (int s = 0; s < NSUB; s++) for (int p = 0; p < DEPTH; p++) model[k][s][p] = '0;
    end
    for (int p = 0; p < DEPTH; p++) h_model[p] = '0;
    for (int k = 0; k < NP; k++) begin
      p_rd[k] = 0; p_wr[k] = 0; p_ra[k] = 0; p_wa[k] = 0; p_len[k] = 1; p_wd[k] = 0;
      for (int p = 0; p < DEPTH; p++) p_model[k][p] = '0;
    end
    repeat (3) tick();
    rst_n = 1'b1;
    tick();

    // ---------------- (b) nor_pim_array: write timing, bursts 1..16, back-to-back
    for (int k = 0; k < NP; k++) begin
      for (int p = 0; p < DEPTH; p++) begin             // fill with random words through the write port
        p_wr[k] = 1'b1; p_wa[k] = AW'(p); p_wd[k] = PDW'($urandom); c0 = 32'(cyc);
        tick();
        p_wr[k] = 1'b0;
        while (!p_cm[k]) tick();
        c1 = 32'(cyc);
        tick();
        if (p == 0) chk((c1 - c0 == PPRG) && p_dn[k] && !p_wbusy[k],
                        $sformatf("(b) p%0d: a write commits %0d cycles after its request (P = %0d), done the cycle after", k, c1 - c0, PPRG));
        p_model[k][p] = p_wd[k];
      end
      u0 = 32'(mon_err);
      for (int len = 1; len <= 16; len++) begin
        p_burst(k, (len * 5) % DEPTH, len);
        p_burst(k, (len * 11 + 3) % DEPTH, 17 - len); // requested in the cycle the previous burst's last word shows
      end
      repeat (PLAT[k] + 2) tick();
      chk(mon_err == int'(u0), $sformatf("(b) p%0d (L %0d, I %0d): 32 bursts of 1..16, back to back: every word at request + L + j I, consecutive addresses, rd_last with the last word only",
                                         k, PLAT[k], PIVL[k]));
    end

    // ---------------- f0-f3: (a) latency, (d) start state, (c) overwrite and busy, (b) bursts, (d) erase
    for (int k = 0; k < 4; k++) begin
      int L;
      L = cyc_of(RDN[k], CLK[k]);
      // (a) latency: a single read
      rd_en[k] = 1'b1; rd_addr[k] = 0; rd_len[k] = 1; c0 = 32'(cyc);
      tick();
      rd_en[k] = 1'b0;
      while (!rd_valid[k]) tick();
      c1 = 32'(cyc);
      tick();
      chk((c1 - c0 == LEXP[k]) && (L == LEXP[k]), $sformatf("(a) f%0d, clock %0d ps, read %0d ns: the word comes %0d cycles after the request (gate: %0d)",
                                               k, CLK[k], RDN[k], c1 - c0, LEXP[k]));
      // (d) start state
      u0 = 32'(mon_err);
      rd_all(k);
      chk(mon_err == int'(u0) && ncnt[k][5] == 0 && ncnt[k][6] == 0, $sformatf("(d) f%0d: every page of every array reads 0 at the start, no ECC event", k));
      // (c) overwrite: bits in both directions, busy 2L + P + 2
      prog(k, 1, 5, 2, 32'hA5C3_0FF0, b);
      chk(b == 2 * L + PEXP[k] + 2, $sformatf("(c) f%0d: a program is busy for %0d cycles (2L + P + 2 = %0d)", k, b, 2 * L + PEXP[k] + 2));
      prog(k, 1, 5, 2, 32'h5A3C_F00F, b);
      u0 = 32'(mon_err);
      rd(k, 5, 1);
      chk((mon_err == int'(u0)) && (rd_data[k][1][95:64] == 32'h5A3C_F00F) && (b == 2 * L + PEXP[k] + 2),
          $sformatf("(c) f%0d: the word is overwritten, 32 bits flip in both directions (no erase)", k));
      for (int i = 0; i < 300; i++) begin
        prog(k, $urandom_range(3), $urandom_range(DEPTH - 1), $urandom_range(7), $urandom, b);
        if (b != 2 * L + PEXP[k] + 2) begin errors++; $display("FAIL: f%0d busy %0d", k, b); end
      end
      u0 = 32'(mon_err);
      rd_all(k);
      chk((mon_err == int'(u0)) && (ncnt[k][1] == 302) && (ncnt[k][2] == 302) && !verr[k],
          $sformatf("(c) f%0d: 300 random words in random pages read back exactly; 302 program operations, 302 verify reads, busy always 2L + P + 2", k));
      // (b) bursts of 1..16 through the flash, back to back
      u0 = 32'(mon_err);
      v0 = ncnt[k][0];
      for (int len = 1; len <= 16; len++) begin
        rd_b2b(k, (len * 7) % DEPTH, len);
        rd_b2b(k, (len * 13 + 1) % DEPTH, 17 - len);
      end
      repeat (L + 2) tick();
      chk((mon_err == int'(u0)) && (ncnt[k][0] - v0 == 4 * 16 * 17),
          $sformatf("(b) f%0d: 32 bursts of 1..16, back to back: every page at request + L + j, consecutive pages, exact data; %0d page reads counted (4 arrays x 272)",
                    k, ncnt[k][0] - v0));
      // (d) erase a sector: it reads 0, the others keep their data
      erase(k, 13, 1'b0, b);
      u0 = 32'(mon_err);
      rd_all(k);
      chk((mon_err == int'(u0)) && (ncnt[k][3] == 1), $sformatf("(d) f%0d: an erased sector (pages 8..15) reads 0, the other sectors are unchanged (erase busy %0d cycles)", k, b));
    end

    // ---------------- (f) ECC on f0: every single and double error of the 266-bit page
    begin
      int n1, ok1, n2, ok2, p;
      for (int a = 0; a < DEPTH; a++)                   // fresh random pages in array 0
        for (int q = 0; q < 8; q++) prog(0, 0, a, q, $urandom, b);
      n1 = 0; ok1 = 0;
      for (int i = 0; i < 266; i++) begin
        p = i % DEPTH;
        c0 = ncnt[0][5]; u0 = ncnt[0][6]; v0 = 32'(mon_err);
        g_f[0].u.g_arr[0].i_arr.mem[p][i] = ~g_f[0].u.g_arr[0].i_arr.mem[p][i];
        rd(0, p, 1);
        g_f[0].u.g_arr[0].i_arr.mem[p][i] = ~g_f[0].u.g_arr[0].i_arr.mem[p][i];
        n1++;
        if ((ncnt[0][5] == c0 + 1) && (ncnt[0][6] == u0) && (mon_err == int'(v0))) ok1++;
      end
      chk(ok1 == 266 && n1 == 266, $sformatf("(f) 256-bit page: %0d of the 266 single-bit errors read back exactly, each counted once as corrected", ok1));
      n2 = 0; ok2 = 0;
      allow_bad[0] = 1'b1;
      for (int i = 0; i < 266; i++)
        for (int j = i + 1; j < 266; j++) begin
          p = (i * 266 + j) % DEPTH;
          c0 = ncnt[0][5]; u0 = ncnt[0][6];
          g_f[0].u.g_arr[0].i_arr.mem[p][i] = ~g_f[0].u.g_arr[0].i_arr.mem[p][i];
          g_f[0].u.g_arr[0].i_arr.mem[p][j] = ~g_f[0].u.g_arr[0].i_arr.mem[p][j];
          rd(0, p, 1);
          g_f[0].u.g_arr[0].i_arr.mem[p][i] = ~g_f[0].u.g_arr[0].i_arr.mem[p][i];
          g_f[0].u.g_arr[0].i_arr.mem[p][j] = ~g_f[0].u.g_arr[0].i_arr.mem[p][j];
          n2++;
          if ((ncnt[0][6] == u0 + 1) && (ncnt[0][5] == c0)) ok2++;
        end
      allow_bad[0] = 1'b0;
      chk(ok2 == 35245 && n2 == 35245 && ue[0] && ce[0],
          $sformatf("(f) 256-bit page: %0d of the %0d double-bit errors flagged uncorrectable (none taken for a single); sticky CE and UE set", ok2, n2));
      u0 = 32'(mon_err);
      rd_all(0);
      chk(mon_err == int'(u0), "(f) after the error tests every page reads exactly (no read returned wrong data without UE)");
      clr[0] = 1'b1; tick(); clr[0] = 1'b0;
      chk(!ce[0] && !ue[0], "(f) clr clears the sticky CE and UE flags");
    end

    // ---------------- (g) retention on f0: power off and on, every page reads the same
    begin
      u0 = 32'(mon_err);
      v0 = 32'(mism[0]);
      g_f[0].u.power_off();
      repeat (5) tick();
      g_f[0].u.power_on();
      repeat (2) tick();
      allow_bad[0] = 1'b1;                              // counted, reported by the check below
      rd_all(0);
      allow_bad[0] = 1'b0;
      chk((mism[0] == int'(v0)) && (mon_err == int'(u0)),
          $sformatf("RETENTION (g): after power-off and power-on every page of f0 reads as before (%0d words differ)", mism[0] - int'(v0)));
    end

    // ---------------- (e) weak cells: page 3, array 1, data bit 7 needs FV loops (FV = 2, 4, 5)
    for (int k = 4; k <= 6; k++) begin
      int need, L;
      need = (k == 4) ? 2 : ((k == 5) ? 4 : 5);
      L = cyc_of(RDN[k], CLK[k]);
      prog(k, 1, 3, 0, 32'h0000_0080, b);
      if (need <= 4)
        chk((ncnt[k][1] == 32'(need)) && (ncnt[k][2] == 32'(need)) && !verr[k] && (ncnt[k][4] == 0) &&
            (b == 2 * L + 9 + 2 + (need - 1) * (L + 9 + 1)),
            $sformatf("(e) a weak cell needing %0d loops: passes with %0d program operations counted, busy %0d cycles", need, ncnt[k][1], b));
      else
        chk((ncnt[k][1] == 4) && verr[k] && (ncnt[k][4] == 1),
            $sformatf("(e) a weak cell needing 5 loops: after %0d program operations the sticky verify error is set and %0d failure counted", ncnt[k][1], ncnt[k][4]));
    end
    begin                                               // the failed page holds one wrong cell: ECC corrects it
      c0 = ncnt[6][5];
      rd(6, 3, 1);
      chk(ncnt[6][5] == c0 + 1, "(e) the page whose program failed reads back corrected (one wrong cell, CE counted)");
    end

    // ---------------- fault modes used by gate V9
    begin
      // f7: mode 2, a flip of bit 9 on the next 2 reads of page 6, array 2
      prog(7, 2, 6, 0, 32'h1234_5678, b);
      rd(7, 6, 1); rd(7, 0, 8); rd(7, 6, 1);
      chk((ncnt[7][5] == 2) && (ncnt[7][6] == 0), $sformatf("mode 2: a flip on the next 2 reads of a page: every read exact, CE = %0d", ncnt[7][5]));
      // f8, f9: mode 4, one or two bits of page 1, array 3 lost at power-on (one power cycle)
      prog(8, 3, 1, 6, 32'hFFFF_FFFF, b);
      prog(9, 3, 1, 6, 32'hFFFF_FFFF, b);
      g_f[8].u.power_off(); g_f[9].u.power_off();
      repeat (3) tick();
      g_f[8].u.power_on(); g_f[9].u.power_on();
      repeat (2) tick();
      allow_bad[9] = 1'b1;
      rd(8, 1, 1); rd(9, 1, 1);
      allow_bad[9] = 1'b0;
      chk((ncnt[8][5] == 1) && (ncnt[8][6] == 0) && ce[8], "mode 4: one bit lost at power-on: the read is corrected, CE = 1");
      chk((ncnt[9][6] == 1) && ue[9], "mode 4: two bits lost at power-on: the read is flagged, UE = 1");
      // f10: mode 1, data bit 4 of page 2, array 0 stuck at 0
      prog(10, 0, 2, 0, 32'h0000_0010, b);
      chk(verr[10] && (ncnt[10][1] == 4) && (ncnt[10][4] == 1), "mode 1: a program over a cell stuck at 0 fails its verify after 4 loops (sticky error, 1 failure)");
      rd(10, 2, 1);
      chk((ncnt[10][5] == 1) && (ncnt[10][6] == 0), "mode 1: the page still reads exactly through ECC (CE = 1)");
    end

    // ---------------- g0: the 64-bit store shape: (d), (c), (f)
    begin
      int n1, ok1, n2, ok2, p;
      u0 = 32'(mon_err);
      for (int a = 0; a < DEPTH; a++) h_rd(a);
      chk(mon_err == int'(u0), "(d) g0 (64-bit words): every word reads 0 at the start");
      for (int a = 0; a < DEPTH; a++) begin
        h_prog(a, 0, $urandom, b); h_prog(a, 1, {8'h00, 24'($urandom)}, b1);
        if ((b != 13) || (b1 != 13)) begin errors++; $display("FAIL: g0 busy %0d %0d", b, b1); end
      end
      h_prog(9, 1, 32'h00FF_00FF, b); h_prog(9, 1, 32'h0000_FF00, b);
      u0 = 32'(mon_err);
      for (int a = 0; a < DEPTH; a++) h_rd(a);
      chk((mon_err == int'(u0)) && (h_cnt[1] == 130), "(c) g0: 130 programs (busy 13 cycles each), every word reads back exactly, overwrite in both directions");
      n1 = 0; ok1 = 0;
      for (int i = 0; i < 72; i++) begin
        p = i % DEPTH;
        c0 = h_cnt[5]; u0 = h_cnt[6]; v0 = 32'(mon_err);
        g0.g_arr[0].i_arr.mem[p][i] = ~g0.g_arr[0].i_arr.mem[p][i];
        h_rd(p);
        g0.g_arr[0].i_arr.mem[p][i] = ~g0.g_arr[0].i_arr.mem[p][i];
        n1++;
        if ((h_cnt[5] == c0 + 1) && (h_cnt[6] == u0) && (mon_err == int'(v0))) ok1++;
      end
      chk(ok1 == 72 && n1 == 72, $sformatf("(f) 64-bit word: %0d of the 72 single-bit errors read back exactly, each counted as corrected", ok1));
      n2 = 0; ok2 = 0;
      h_allow = 1'b1;
      for (int i = 0; i < 72; i++)
        for (int j = i + 1; j < 72; j++) begin
          p = (i * 72 + j) % DEPTH;
          c0 = h_cnt[5]; u0 = h_cnt[6];
          g0.g_arr[0].i_arr.mem[p][i] = ~g0.g_arr[0].i_arr.mem[p][i];
          g0.g_arr[0].i_arr.mem[p][j] = ~g0.g_arr[0].i_arr.mem[p][j];
          h_rd(p);
          g0.g_arr[0].i_arr.mem[p][i] = ~g0.g_arr[0].i_arr.mem[p][i];
          g0.g_arr[0].i_arr.mem[p][j] = ~g0.g_arr[0].i_arr.mem[p][j];
          n2++;
          if ((h_cnt[6] == u0 + 1) && (h_cnt[5] == c0)) ok2++;
        end
      h_allow = 1'b0;
      chk(ok2 == 2556 && n2 == 2556 && h_ue, $sformatf("(f) 64-bit word: %0d of the %0d double-bit errors flagged uncorrectable", ok2, n2));
      u0 = 32'(mon_err);
      for (int a = 0; a < DEPTH; a++) h_rd(a);
      chk(mon_err == int'(u0), "(f) g0: every word reads exactly after the error tests");
    end

    chk(mon_err == 0, $sformatf("monitors: %0d errors over every sensed word", mon_err));
    $display("RESULT: %0d checks, %0d failed", checks, errors);
    if (errors == 0) $display("PASS"); else $display("FAIL");
    $finish;
  end
endmodule

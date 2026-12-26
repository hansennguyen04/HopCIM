// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// Unit bench of rtl/nor_flash.sv (docs/nor/NOR_GATES.md N7 (a)-(d), and the simulation-only power and fault models used
// by N8). Run by sim/run_nor_unit.sh with the plusargs below and +NOR_FAIL_OK (verify failures are expected here).
// Instances (small arrays, the default program and erase times):
//   u0  ID 20  no fault: (a) a program clears bits only, (b) a 0 cannot be programmed back to 1 (verify error, sticky,
//              counted, cleared by clr), (c) erase of one sector then program is exact and leaves other sectors alone,
//              timing of program and erase, sense latch holds, power off/on keeps the cells (with +define+NOR_VOLATILE,
//              the negative control, this check must fail)
//   u1-u3 ID 21-23  a weak cell needing 2, 4, 5 pulses (MAX_PULSES = 4): (d)
//   u4  ID 24  a cell stuck at 0: reads 0, a program of 1 there fails verify
//   u5  ID 25  a transient flip on the next 2 senses of one word
//   u6  ID 26  a cell that loses its charge at the next power-on (reads erased)
`timescale 1ns / 1ps

module tb_nor_flash;
  localparam int NSUB = 4, W = 32, DEPTH = 64, SECTOR = 8, PROG_CYC = 41, MAX_PULSES = 4, ERASE_CYC = 4096;
  localparam int AW = $clog2(DEPTH), SBW = $clog2(NSUB), NI = 7;

  logic clk = 1'b0, rst_n = 1'b0;
  always #5 clk = ~clk;

  logic           rd_en [NI], pg_req [NI], er_req [NI], er_all [NI], clr [NI], go [NI];
  logic [AW-1:0]  rd_addr [NI], pg_addr [NI], er_addr [NI];
  logic [SBW-1:0] pg_sub [NI];
  logic [W-1:0]   pg_data [NI];
  logic [W-1:0]   rd_data [NI][NSUB];
  logic           rdy [NI], active [NI], verr [NI];
  logic [31:0]    n_sense [NI], n_pulse [NI], n_verify [NI], n_erase [NI], n_fail [NI];

  for (genvar k = 0; k < NI; k++) begin : g_u
    nor_flash #(.NSUB(NSUB), .W(W), .DEPTH(DEPTH), .SECTOR(SECTOR), .PROG_CYC(PROG_CYC), .MAX_PULSES(MAX_PULSES),
                .ERASE_CYC(ERASE_CYC), .ID(20 + k)) u (
        .clk_i(clk), .rst_ni(rst_n), .rd_en_i(rd_en[k]), .rd_addr_i(rd_addr[k]), .rd_data_o(rd_data[k]),
        .go_i(go[k]), .pg_req_i(pg_req[k]), .pg_sub_i(pg_sub[k]), .pg_addr_i(pg_addr[k]), .pg_data_i(pg_data[k]),
        .er_req_i(er_req[k]), .er_all_i(er_all[k]), .er_addr_i(er_addr[k]), .clr_i(clr[k]), .rdy_o(rdy[k]),
        .active_o(active[k]), .verr_o(verr[k]), .n_sense_o(n_sense[k]), .n_pulse_o(n_pulse[k]),
        .n_verify_o(n_verify[k]), .n_erase_o(n_erase[k]), .n_fail_o(n_fail[k]));
  end

  int errors = 0, checks = 0;
  task automatic chk(bit ok, string what);
    checks++;
    if (!ok) begin errors++; $display("FAIL: %s", what); end
    else $display("ok:   %s", what);
  endtask

  task automatic tick(); @(posedge clk); #1; endtask

  // program one word; returns the cycles from the request edge until rdy is back
  task automatic prog(int k, int sub, int addr, logic [W-1:0] data, output int cyc);
    while (!rdy[k]) tick();
    pg_req[k] = 1'b1; pg_sub[k] = SBW'(sub); pg_addr[k] = AW'(addr); pg_data[k] = data;
    tick();
    pg_req[k] = 1'b0;
    cyc = 1;
    while (!rdy[k]) begin tick(); cyc++; end
  endtask

  task automatic erase(int k, int addr, bit all, output int cyc);
    while (!rdy[k]) tick();
    er_req[k] = 1'b1; er_addr[k] = AW'(addr); er_all[k] = all;
    tick();
    er_req[k] = 1'b0;
    cyc = 1;
    while (!rdy[k]) begin tick(); cyc++; end
  endtask

  // sense one word: the latch holds it from the next cycle on
  task automatic sense(int k, int addr, output logic [W-1:0] q [NSUB]);
    rd_en[k] = 1'b1; rd_addr[k] = AW'(addr);
    tick();
    rd_en[k] = 1'b0;
    q = rd_data[k];
  endtask

  initial begin
    logic [W-1:0] q [NSUB], q2 [NSUB];
    int c, c1, c2;
    int unsigned p0, f0;
    for (int k = 0; k < NI; k++) begin
      rd_en[k] = 0; pg_req[k] = 0; er_req[k] = 0; er_all[k] = 0; clr[k] = 0; go[k] = 1;
      rd_addr[k] = '0; pg_addr[k] = '0; er_addr[k] = '0; pg_sub[k] = '0; pg_data[k] = '0;
    end
    repeat (3) tick();
    rst_n = 1'b1;
    tick();

    // ------------------------------------------------------------ u0: (a) (b) (c), timing, latch, power
    sense(0, 5, q);
    chk(q[0] == '1 && q[3] == '1, "delivered erased: every cell reads 1");
    prog(0, 2, 5, 32'hF0F0_1234, c);
    sense(0, 5, q);
    chk(q[2] == 32'hF0F0_1234 && q[1] == '1, $sformatf("(a) program of an erased word is exact; other sub-arrays untouched (%h)", q[2]));
    chk(c == PROG_CYC + 5, $sformatf("one-pulse program busy for %0d cycles (PROG_CYC + 5 = %0d: wait, sense, pulse, verify)", c, PROG_CYC + 5));
    prog(0, 2, 5, 32'hF0F0_1230, c);
    sense(0, 5, q);
    chk(q[2] == 32'hF0F0_1230 && !verr[0], "(a) a second program that only clears bits is exact");
    p0 = n_pulse[0]; f0 = n_fail[0];
    prog(0, 2, 5, 32'h0F0F_1234, c);
    sense(0, 5, q);
    chk(q[2] == (32'hF0F0_1230 & 32'h0F0F_1234), $sformatf("(b) programming 0s back to 1 leaves cell AND data (%h)", q[2]));
    chk(verr[0] && n_fail[0] == f0 + 1, "(b) the verify error is set and the failure counted");
    chk(n_pulse[0] == p0 + MAX_PULSES, $sformatf("(b) the program tried MAX_PULSES = %0d pulses (%0d)", MAX_PULSES, n_pulse[0] - p0));
    chk(c == MAX_PULSES * (PROG_CYC + 2) + 3, $sformatf("(b) busy for %0d cycles (%0d)", c, MAX_PULSES * (PROG_CYC + 2) + 3));
    repeat (5) tick();
    chk(verr[0], "(b) the verify error is sticky");
    clr[0] = 1'b1; tick(); clr[0] = 1'b0;
    chk(!verr[0], "(b) clr clears it");
    prog(0, 1, 13, 32'h1357_9BDF, c);                 // sector 1 (words 8..15)
    erase(0, 7, 1'b0, c);                             // sector 0 (words 0..7)
    chk(c == ERASE_CYC + SECTOR + 2, $sformatf("(c) sector erase busy for %0d cycles (ERASE_CYC + SECTOR + 2 = %0d)", c, ERASE_CYC + SECTOR + 2));
    sense(0, 5, q);
    chk(q[2] == '1, "(c) the erased sector reads all ones");
    sense(0, 13, q);
    chk(q[1] == 32'h1357_9BDF, "(c) the other sector is unchanged");
    prog(0, 2, 5, 32'h0F0F_1234, c);
    sense(0, 5, q);
    chk(q[2] == 32'h0F0F_1234 && !verr[0], "(c) erase then program is exact");
    // the sense latch holds its word while other things happen (no sense)
    sense(0, 13, q);
    repeat (7) tick();
    chk(rd_data[0][1] == 32'h1357_9BDF, "the sense latch holds its word until the next sense");
    // a program waits for go (the owner's permission) and does not disturb the latch meanwhile
    go[0] = 1'b0;
    pg_req[0] = 1'b1; pg_sub[0] = 0; pg_addr[0] = 20; pg_data[0] = 32'hAAAA_5555; tick(); pg_req[0] = 1'b0;
    repeat (10) tick();
    chk(!rdy[0] && !active[0] && n_pulse[0] == p0 + MAX_PULSES + 2, "a buffered program waits for go (not active, no pulse)");
    sense(0, 13, q);
    chk(q[1] == 32'h1357_9BDF, "the array can be sensed while a program waits");
    go[0] = 1'b1;
    while (!rdy[0]) tick();
    sense(0, 20, q);
    chk(q[0] == 32'hAAAA_5555, "the program runs once go is given");
    // whole-array erase
    erase(0, 0, 1'b1, c);
    chk(c == ERASE_CYC + DEPTH + 2, $sformatf("whole-array erase busy for %0d cycles (%0d)", c, ERASE_CYC + DEPTH + 2));
    sense(0, 13, q); sense(0, 20, q2);
    chk(q[1] == '1 && q2[0] == '1, "whole-array erase clears every sector");
    chk(n_erase[0] == 2, $sformatf("erases counted (%0d)", n_erase[0]));
    // power off and on: the cells keep their contents (with NOR_VOLATILE they do not: negative control)
    for (int a = 0; a < DEPTH; a++) prog(0, a % NSUB, a, 32'h0123_4567 ^ (32'(a) * 32'h9E37_79B9), c);
    g_u[0].u.power_off();
    repeat (20) tick();
    g_u[0].u.power_on();
    repeat (3) tick();
    begin
      int bad = 0;
      for (int a = 0; a < DEPTH; a++) begin
        sense(0, a, q);
        if (q[a % NSUB] != (32'h0123_4567 ^ (32'(a) * 32'h9E37_79B9))) bad++;
      end
      chk(bad == 0, $sformatf("RETENTION: after power off and on, %0d of %0d programmed words differ", bad, DEPTH));
    end

    // ------------------------------------------------------------ u1-u3: (d) weak cells (plusargs: word 3, sub 1, bit 7)
    for (int k = 1; k <= 3; k++) begin
      int need = (k == 1) ? 2 : (k == 2) ? 4 : 5;
      prog(k, 1, 3, 32'hFFFF_FF00, c);
      sense(k, 3, q);
      if (need <= MAX_PULSES)
        chk(q[1] == 32'hFFFF_FF00 && !verr[k] && n_pulse[k] == need && n_verify[k] == need,
            $sformatf("(d) a weak cell needing %0d pulses: programmed with %0d pulses and verifies, no error", need, n_pulse[k]));
      else
        chk(q[1][7] && verr[k] && n_pulse[k] == MAX_PULSES && n_fail[k] == 1,
            $sformatf("(d) a weak cell needing %0d > MAX_PULSES pulses: error after %0d pulses, the cell still 1", need, n_pulse[k]));
    end

    // ------------------------------------------------------------ u4: stuck at 0 (word 2, sub 0, bit 4)
    sense(4, 2, q);
    chk(q[0] == 32'hFFFF_FFEF, $sformatf("stuck-at-0 cell reads 0 in an erased word (%h)", q[0]));
    prog(4, 0, 2, 32'hFFFF_FFFF, c);
    chk(verr[4], "programming 1 over the stuck cell fails verify");

    // ------------------------------------------------------------ u5: transient flips (word 6, sub 2, bit 9, next 2 senses)
    prog(5, 2, 6, 32'h0000_0000, c);
    sense(5, 6, q);  sense(5, 6, q2);
    chk(q[2] == 32'h0000_0200 && q2[2] == 32'h0000_0200 && !verr[5], "a transient flip shows on the next 2 senses only (verify unaffected)");
    sense(5, 6, q);
    chk(q[2] == 32'h0, "the third sense is correct");

    // ------------------------------------------------------------ u6: retention loss at power-on (word 1, sub 3, bit 0)
    prog(6, 3, 1, 32'h0000_0000, c);
    sense(6, 1, q);
    chk(q[3] == 32'h0, "programmed word reads 0 before the power event");
    g_u[6].u.power_off(); repeat (5) tick(); g_u[6].u.power_on(); repeat (3) tick();
    sense(6, 1, q);
    chk(q[3] == 32'h1, $sformatf("the weak cell reads erased after power-on (%h)", q[3]));

    $display("RESULT: %0d checks, %0d failed", checks, errors);
    if (errors == 0) $display("PASS"); else $display("FAIL");
    $finish;
  end
endmodule

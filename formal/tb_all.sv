// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// R6 and the first half of R7 (docs/FORMAL_NET2_PLAN.md): ResNet8's real program on the RTL in simulation, inside the harness of the proof. In every cycle every assumption
// (E1 to E9), both theorems and, with INV, every helper invariant are checked; the first one that fails stops the run. Also checked: logits, class, and the checker's count.
//   run from the repository: +NIMG=<images, up to 4>       vectors: tb/net2_vec (model/gen_net2_vectors.py)
`timescale 1ns / 1ps
module tb_all;
  localparam int TW = 7, NT = 86, NOP = 14;
  logic clk = 0, start = 0, dsc_we = 0, prm_we = 0, img_we = 0, w_we = 0;
  always #5 clk = ~clk;
  logic [3:0]  nops = 4'(NOP);
  logic [6:0]  dsc_addr = 0;
  logic [31:0] dsc_data = 0, prm_data = 0, w_data = 0;
  logic [10:0] prm_addr = 0;
  logic [1:0]  prm_field = 0, w_word = 0;
  logic [9:0]  img_addr = 0;
  logic [23:0] img_data = 0;
  logic [TW-1:0] w_tile = 0;
  logic [5:0]  w_row = 0;
  count_rtl_all #(.TW(TW)) m (.clk, .start, .dsc_we, .prm_we, .img_we, .dbg_re(1'b0), .act_we(1'b0), .w_we, .nops, .logit_addr('0), .dsc_addr, .dsc_data, .prm_data, .act_wdata('0), .w_data,
      .prm_addr, .prm_field, .w_word, .img_addr, .img_data, .dbg_addr('0), .w_tile, .w_row);
  logic [31:0] tiles [NT * 256], params [640 * 3], desc [NOP * 8];
  logic [23:0] img [4 * 1024];
  logic [7:0]  exl [40], excls [4];
  int nimg, wrong = 0, legal = 0;
  longint unsigned cyc = 0, t0, dt;
  always @(posedge clk) cyc <= cyc + 1;
  always @(posedge clk) if (m.g.rst_n && m.g.c.fin) begin legal++; $display("  operation %0d: formula %0d cycles", m.g.c.lay_o, m.chk.cyc); end
  task automatic tick(); @(posedge clk); #1; endtask
  initial begin
    if (!$value$plusargs("NIMG=%d", nimg)) nimg = 4;
    $readmemh("tb/net2_vec/tiles.hex", tiles); $readmemh("tb/net2_vec/params.hex", params); $readmemh("tb/net2_vec/desc.hex", desc);
    if ($test$plusargs("ILLEGAL")) desc[8][22:19] = 4'd2;        // control: record 1 with one row tile too few
    $readmemh("tb/net2_vec/img.hex", img); $readmemh("tb/net2_vec/logits.hex", exl); $readmemh("tb/net2_vec/cls.hex", excls);
    repeat (4) tick();
    // NOR branch: one program per word, taken when the flash is ready (2L + P + 2 cycles each, 13 at the defaults); the run starts after the last one
    for (int t = 0; t < NT * 256; t++) begin
      while (!m.g.eng.w_rdy_o) tick();
      w_we = 1; {w_tile, w_row, w_word} = (TW + 8)'(t); w_data = tiles[t]; tick(); w_we = 0;
    end
    while (!m.g.eng.w_rdy_o) tick();
    prm_we = 1; for (int e = 0; e < 640; e++) for (int f = 0; f < 3; f++) begin prm_addr = 11'(e); prm_field = 2'(f); prm_data = params[e * 3 + f]; tick(); end prm_we = 0;
    dsc_we = 1; for (int w = 0; w < NOP * 8; w++) begin dsc_addr = 7'(w); dsc_data = desc[w]; tick(); end dsc_we = 0;
    for (int i = 0; i < nimg; i++) begin
      img_we = 1; for (int p = 0; p < 1024; p++) begin img_addr = 10'(p); img_data = img[i * 1024 + p]; tick(); end img_we = 0;
      start = 1; t0 = cyc; tick(); start = 0;
      while (m.g.busy) begin tick(); if (cyc - t0 > 200000) begin $display("hangs"); $fatal(1, "hangs"); end end
      dt = cyc - t0;
      tick();                                           // done_o: the theorem's own statement (t_sum) is checked at this edge
      for (int n = 0; n < 10; n++) if (m.g.dut.logits[n] !== exl[i * 10 + n]) wrong++;
      if (m.g.dut.class_o !== excls[i][3:0]) wrong++;
      $display("image %0d: %0d cycles, the checker's sum %0d, %0d records legal, %0d wrong outputs so far", i, dt, m.chk.sum, legal, wrong); legal = 0;
      if (longint'(m.chk.sum) != dt) $fatal(1, "count");
      repeat (3) tick();
    end
    $display("%0d images: no assertion failed; %0d wrong outputs", nimg, wrong); $finish;
  end
endmodule

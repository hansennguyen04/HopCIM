// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// Bench of cim_gseq's dense mode in cim_endpoint (SEQ_DENSE): MLPerf Tiny's anomaly detection network (docs/AD_GATES.md; vectors: model/gen_ad_vectors.py).
//   no argument              AD1 and AD3: 20 windows; every layer's output against the integer model, and the cycles of every layer
//   +VDIR=<shard> +NWIN=<n>  AD2: n windows; the 640 output bytes of each are written to <shard>/out.hex (sim/ad_check.py hashes them)
// A run of n operations starts from the input, which the second layer overwrites, so the input is written before every run. Cycles: as in tb_cim_net2.
`timescale 1ns / 1ps

module tb_cim_ad;
  import xheep_obi_pkg::*;
  localparam logic [31:0] BASE = 32'hC004_0000;
  localparam int NT = 266, NP = 1680, NOP = 10, NLW = 20, NWMAX = 4000;
  localparam int OUTS [NOP] = '{128, 128, 128, 128, 8, 128, 128, 128, 128, 640};
  localparam int PRED [NOP] = '{765, 180, 180, 180, 54, 101, 180, 180, 180, 756};      // model/ad_prediction.json

  logic clk = 1'b0, rst_n = 1'b0;
  always #5 clk = ~clk;
  xheep_obi_req_t req;
  xheep_obi_rsp_t rsp;
  logic irq;
  cim_endpoint #(.TILES(272), .SEQ_S(1'b1), .SEQ_DWU(4), .SEQ_NET2(1'b1), .SEQ_DENSE(1'b1)) dut (.clk_i(clk), .rst_ni(rst_n), .obi_req_i(req),
      .obi_rsp_o(rsp), .irq_o(irq), .pdm_clk_o(), .pdm_data_i(1'b0));

  logic [31:0] tiles [NT * 256], params [NP * 3], desc [NOP * 8];
  logic [31:0] win [NWMAX * 160], exp [NLW * NOP * 160];
  int errors = 0, lost = 0, margin_err = 0, nwin, f;
  longint unsigned cyc = 0, cc, prev, cmin = 64'hFFFF_FFFF_FFFF_FFFF, cmax = 0;
  longint unsigned opc [NLW][NOP];
  string vdir;
  always @(posedge clk) cyc <= cyc + 1;

  // the rewrite margin of NET2_GATES.md (Gather), as in tb_cim_net2: no lane writes the entry the engine's stage 1 reads at the same edge
  always @(posedge clk) if (rst_n && dut.i_engine.v1 && dut.i_engine.xw_we_i)
    for (int l = 0; l < 8; l++) begin
      logic [5:0] r;
      r = dut.i_engine.xw_row_i + {3'd0, 3'(l) - dut.i_engine.xw_row_i[2:0]};
      if (dut.i_engine.xw_mask_i[l] && (dut.i_engine.xw_bank_i == dut.i_engine.m1.bank) && (r[5:3] == dut.i_engine.m1.grp)) margin_err++;
    end

  task automatic tick(); @(posedge clk); #1; endtask
  task automatic wr(input logic [31:0] a, input logic [31:0] d);
    req.req = 1'b1; req.we = 1'b1; req.be = 4'hF; req.addr = BASE + a; req.wdata = d;
    forever begin @(negedge clk); if (rsp.gnt) break; end
    tick(); req.req = 1'b0; req.we = 1'b0;
  endtask
  task automatic rd(input logic [31:0] a, output logic [31:0] d);
    req.req = 1'b1; req.we = 1'b0; req.be = 4'hF; req.addr = BASE + a; req.wdata = '0;
    forever begin @(negedge clk); if (rsp.gnt) break; end
    tick(); req.req = 1'b0;
    while (!rsp.rvalid) tick();
    d = rsp.rdata;
    tick();
  endtask
  task automatic run(input int i, input int n, output longint unsigned c);
    logic [31:0] d;
    longint unsigned t0;
    for (int w = 0; w < 160; w++) wr(32'h1_0000 + 32'(w) * 4, win[i * 160 + w]);          // input: ACT bank 0
    wr(32'h7204, 32'd2);
    t0 = cyc;
    wr(32'h7200, 32'h8000_0000 | 32'(n));
    while (dut.gs_busy) tick();
    c = cyc - t0;
    repeat (2) tick();                                       // the done flag is set one cycle after busy falls
    rd(32'h7204, d);
    if (d[2] || !d[1]) lost++;
  endtask

  initial begin
    logic [31:0] d;
    $readmemh("tb/ad_vec/tiles.hex", tiles);
    $readmemh("tb/ad_vec/params.hex", params);
    $readmemh("tb/ad_vec/desc.hex", desc);
    req = '0;
    repeat (4) tick(); rst_n = 1'b1; repeat (4) tick();
    wr(32'h7208, 32'd1);
    for (int t = 0; t < NT; t++) begin
      if (t % 128 == 0) wr(32'h720C, 32'(t / 128));
      for (int w = 0; w < 256; w++) wr(32'h2_0000 + 32'(t % 128) * 1024 + 32'(w) * 4, tiles[t * 256 + w]);
    end
    for (int e = 0; e < NP; e++) begin
      if (e % 512 == 0) wr(32'h720C, 32'(e / 512));
      for (int k = 0; k < 3; k++) wr(32'hC000 + 32'(e % 512) * 16 + 32'(k) * 4, params[e * 3 + k]);
    end
    for (int o = 0; o < NOP; o++) for (int w = 0; w < 8; w++) wr(32'h7000 + 32'(o) * 32 + 32'(w) * 4, desc[o * 8 + w]);

    if (!$value$plusargs("VDIR=%s", vdir)) begin
      $readmemh("tb/ad_vec/win.hex", win, 0, NLW * 160 - 1);
      $readmemh("tb/ad_vec/exp.hex", exp);
      for (int i = 0; i < NLW; i++) begin
        prev = 0;
        for (int o = 0; o < NOP; o++) begin
          int bad;
          bad = 0;
          run(i, o + 1, cc);
          opc[i][o] = cc - prev; prev = cc;
          for (int b = 0; b < OUTS[o]; b += 4) begin                                        // layer o is in bank 1, 0, 1, 0, ...
            rd(32'h1_0000 + ((o % 2 == 0) ? 32'h4000 : 32'h0) + 32'(b), d);
            for (int k = 0; k < 4; k++) if (d[8*k +: 8] !== exp[(i * NOP + o) * 160 + b / 4][8*k +: 8]) bad++;
          end
          errors += bad;
          if (bad != 0) $display("window %0d layer d%0d: %0d of %0d bytes wrong", i, o, bad, OUTS[o]);
        end
        for (int o = 0; o < NOP; o++) if (opc[i][o] != opc[0][o]) begin errors++; $display("window %0d layer d%0d: cycles differ from window 0", i, o); end
      end
      prev = 0;
      for (int o = 0; o < NOP; o++) begin
        $display("layer d%0d: %0d cycles, predicted %0d, difference %0d", o, opc[0][o], PRED[o], int'(opc[0][o]) - PRED[o]);
        prev += opc[0][o];
      end
      $display("total: %0d cycles, predicted 2756, difference %0d", prev, int'(prev) - 2756);
      $display("AD1 %0d windows x %0d layers: %0d errors, %0d lost results, %0d margin violations", NLW, NOP, errors, lost, margin_err);
    end else begin
      void'($value$plusargs("NWIN=%d", nwin));
      if (nwin > NWMAX) $fatal(1, "too many windows");
      $readmemh({vdir, "/in.hex"}, win, 0, nwin * 160 - 1);
      f = $fopen({vdir, "/out.hex"}, "w");
      for (int i = 0; i < nwin; i++) begin
        run(i, NOP, cc);
        if (cc < cmin) cmin = cc;
        if (cc > cmax) cmax = cc;
        for (int w = 0; w < 160; w++) begin rd(32'h1_0000 + 32'(w) * 4, d); $fdisplay(f, "%08x", d); end
      end
      $fclose(f);
      $display("AD2 %0d windows: cycles %0d..%0d, %0d lost results, %0d margin violations", nwin, cmin, cmax, lost, margin_err);
    end
    if (errors + lost + margin_err == 0) $display("PASS"); else $display("FAIL");
    $finish;
  end
endmodule

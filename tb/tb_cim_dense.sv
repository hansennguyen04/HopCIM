// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// Generic bench of cim_gseq's dense mode: runs whatever program model/hopcim_flow.py --emit wrote (docs/NET4_GATES.md). Nothing about the network
// is written here: the layer table comes from <PDIR>/net.hex (layers, tiles, parameter entries, inputs, then outputs and predicted cycles per layer).
//   +PDIR=<dir>              the program and the every-layer vectors (default tb/net4_vec): tiles.hex, params.hex, desc.hex, net.hex, win.hex, exp.hex
//   no other argument        N2 and N4: every layer of the inputs in win.hex against exp.hex, and the cycles of every layer
//   +VDIR=<shard> +NWIN=<n>  N3: n inputs from <shard>/in.hex; the last layer's outputs of each are written to <shard>/out.hex
// A run of n layers starts from the input, which the second layer overwrites, so the input is written before every run. Cycles: go to busy low.
// -GGCONV=1: the endpoint with cim_gseq's general convolution mode (docs/NET5_GATES.md, ARM CNN-S; its layer table is read the same way).
`timescale 1ns / 1ps

module tb_cim_dense #(parameter bit GCONV = 1'b0);
  import xheep_obi_pkg::*;
  localparam logic [31:0] BASE = 32'hC004_0000;
  localparam int TMAX = 128, PMAX = 2048, OPMAX = 15, LWMAX = 20, NWMAX = 4000, IWMAX = 512, EWMAX = 8192;

  logic clk = 1'b0, rst_n = 1'b0;
  always #5 clk = ~clk;
  xheep_obi_req_t req;
  xheep_obi_rsp_t rsp;
  logic irq;
  cim_endpoint #(.TILES(128), .SEQ_S(1'b1), .SEQ_DWU(4), .SEQ_NET2(1'b1), .SEQ_DENSE(1'b1), .SEQ_GCONV(GCONV)) dut (.clk_i(clk), .rst_ni(rst_n), .obi_req_i(req),
      .obi_rsp_o(rsp), .irq_o(irq), .pdm_clk_o(), .pdm_data_i(1'b0));

  logic [31:0] net [3 + 2 * OPMAX + 1];
  logic [31:0] tiles [TMAX * 256], params [PMAX * 3], desc [OPMAX * 8];
  logic [31:0] win [NWMAX * IWMAX / 8], exp [LWMAX * OPMAX * EWMAX / 4];
  int nop, nt, np, nin, iw, ew, maxout, nlw, nwin, f, errors = 0, lost = 0, margin_err = 0;
  int outs [OPMAX], pred [OPMAX];
  longint unsigned cyc = 0, cc, prev, cmin = 64'hFFFF_FFFF_FFFF_FFFF, cmax = 0, total;
  longint unsigned opc [LWMAX][OPMAX];
  string pdir, vdir;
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
    for (int w = 0; w < iw; w++) wr(32'h1_0000 + 32'(w) * 4, win[i * iw + w]);              // input: ACT bank 0, 64-bit words (high half writes)
    wr(32'h7204, 32'd2);
    t0 = cyc;
    wr(32'h7200, 32'h8000_0000 | 32'(n));
    while (dut.gs_busy) tick();
    c = cyc - t0;
    repeat (2) tick();                                       // the done flag is set one cycle after busy falls
    rd(32'h7204, d);
    if (d[2] || !d[1]) lost++;
  endtask
  function automatic logic [31:0] obank(input int o);        // layer o writes bank 1, 0, 1, 0, ... (the flow's records)
    return (o % 2 == 0) ? 32'h4000 : 32'h0;
  endfunction

  initial begin
    logic [31:0] d;
    if (!$value$plusargs("PDIR=%s", pdir)) pdir = "tb/net4_vec";
    $readmemh({pdir, "/net.hex"}, net);
    nop = int'(net[0]); nt = int'(net[1]); np = int'(net[2]); nin = int'(net[3]);
    if (nop > OPMAX || nt > TMAX || np > PMAX) $fatal(1, "program larger than the bench");
    maxout = 0;
    for (int o = 0; o < nop; o++) begin
      outs[o] = int'(net[4 + 2 * o]); pred[o] = int'(net[5 + 2 * o]);
      if (outs[o] > maxout) maxout = outs[o];
    end
    iw = 2 * ((nin + 7) / 8);                                // 32-bit words of one input (whole 64-bit ACT words)
    ew = (maxout + 3) / 4;                                   // 32-bit words of one layer's expected output
    if (iw > IWMAX || ew > EWMAX) $fatal(1, "vectors larger than the bench");
    $readmemh({pdir, "/tiles.hex"}, tiles, 0, nt * 256 - 1);
    $readmemh({pdir, "/params.hex"}, params, 0, np * 3 - 1);
    $readmemh({pdir, "/desc.hex"}, desc, 0, nop * 8 - 1);
    req = '0;
    repeat (4) tick(); rst_n = 1'b1; repeat (4) tick();
    wr(32'h7208, 32'd1);
    for (int t = 0; t < nt; t++) for (int w = 0; w < 256; w++) wr(32'h2_0000 + 32'(t) * 1024 + 32'(w) * 4, tiles[t * 256 + w]);
    for (int e = 0; e < np; e++) begin
      if (e % 512 == 0) wr(32'h720C, 32'(e / 512));
      for (int k = 0; k < 3; k++) wr(32'hC000 + 32'(e % 512) * 16 + 32'(k) * 4, params[e * 3 + k]);
    end
    wr(32'h720C, 32'd0);
    for (int o = 0; o < nop; o++) for (int w = 0; w < 8; w++) wr(32'h7000 + 32'(o) * 32 + 32'(w) * 4, desc[o * 8 + w]);
    $display("program %s: %0d layers, %0d tiles, %0d parameter entries, %0d inputs", pdir, nop, nt, np, nin);

    if (!$value$plusargs("VDIR=%s", vdir)) begin
      nlw = LWMAX;
      if (nlw * nop * ew > LWMAX * OPMAX * EWMAX / 4 || nlw * iw > NWMAX * IWMAX / 8) $fatal(1, "vectors larger than the bench");
      $readmemh({pdir, "/win.hex"}, win, 0, nlw * iw - 1);
      $readmemh({pdir, "/exp.hex"}, exp, 0, nlw * nop * ew - 1);
      for (int i = 0; i < nlw; i++) begin
        prev = 0;
        for (int o = 0; o < nop; o++) begin
          int bad;
          bad = 0;
          run(i, o + 1, cc);
          opc[i][o] = cc - prev; prev = cc;
          for (int b = 0; b < outs[o]; b += 4) begin
            rd(32'h1_0000 + obank(o) + 32'(b), d);
            for (int k = 0; k < 4 && b + k < outs[o]; k++) if (d[8*k +: 8] !== exp[(i * nop + o) * ew + b / 4][8*k +: 8]) bad++;
          end
          errors += bad;
          if (bad != 0) $display("input %0d layer d%0d: %0d of %0d bytes wrong", i, o, bad, outs[o]);
        end
        for (int o = 0; o < nop; o++) if (opc[i][o] != opc[0][o]) begin errors++; $display("input %0d layer d%0d: cycles differ from input 0", i, o); end
      end
      total = 0;
      for (int o = 0; o < nop; o++) begin
        $display("layer d%0d: %0d cycles, predicted %0d, difference %0d", o, opc[0][o], pred[o], int'(opc[0][o]) - pred[o]);
        total += opc[0][o];
      end
      prev = 0;
      for (int o = 0; o < nop; o++) prev += longint'(pred[o]);
      $display("total: %0d cycles, predicted %0d, difference %0d", total, prev, int'(total) - int'(prev));
      $display("N2 %0d inputs x %0d layers: %0d errors, %0d lost results, %0d margin violations", nlw, nop, errors, lost, margin_err);
    end else begin
      void'($value$plusargs("NWIN=%d", nwin));
      if (nwin > NWMAX || nwin * iw > NWMAX * IWMAX / 8) $fatal(1, "too many inputs");
      $readmemh({vdir, "/in.hex"}, win, 0, nwin * iw - 1);
      f = $fopen({vdir, "/out.hex"}, "w");
      for (int i = 0; i < nwin; i++) begin
        run(i, nop, cc);
        if (cc < cmin) cmin = cc;
        if (cc > cmax) cmax = cc;
        for (int b = 0; b < outs[nop - 1]; b += 4) begin rd(32'h1_0000 + obank(nop - 1) + 32'(b), d); $fdisplay(f, "%08x", d); end
      end
      $fclose(f);
      $display("N3 %0d inputs: cycles %0d..%0d, %0d lost results, %0d margin violations", nwin, cmin, cmax, lost, margin_err);
    end
    if (errors + lost + margin_err == 0) $display("PASS"); else $display("FAIL");
    $finish;
  end
endmodule

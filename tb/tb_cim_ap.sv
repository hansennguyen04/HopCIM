// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// HopCIM-AP live-path testbench (docs/HOPCIM_AP_GATES.md, AP1 and AP2): the stream of model/gen_ap_vectors.py (noise
// floor, keyword, floor, a loud onset in the newest ring slot) as PDM on the microphone pin, with AP_CTRL = APC
// (1: level gate; 3: level gate and power domains). The "CPU" enables the audio path and, on every decision interrupt,
// checks against the vectors:
//   - the decision is the next scheduled decision (every NET_K hops from hop 49) that the golden gate launches
//     (hopcim_ap.gate): no skipped decision raises an interrupt, and none is missed;
//   - its 12 logits and class equal the golden model's for that hop's window;
//   - AUD_STATUS's decision count = launched decisions so far, AP_NSKIP_D = skipped decisions before it, and their sum
//     is the number of scheduled decisions so far;
//   - AP_F equals the golden tracker after that hop;
//   - no overrun.
// At the end: no extra interrupt, AP_NSKIP = all skipped decisions, and every hop processed.
`timescale 1ns / 1ps

module tb_cim_ap #(
    parameter int unsigned CLKDIV = 15,
    parameter int unsigned NET_K  = 1,
    parameter int unsigned APC    = 1                   // AP_CTRL: [0] gate, [1] domains
);
  import xheep_obi_pkg::*;
  localparam logic [31:0] BASE = 32'hC004_0000;
  localparam int NT = 61, T0 = 8, NBMAX = 4000000, NHMAX = 256;

  logic clk = 1'b0, rst_n = 1'b0;
  always #5 clk = ~clk;
  xheep_obi_req_t req;
  xheep_obi_rsp_t rsp;
  logic irq, pdm_clk, pdm_data = 1'b0;

  cim_endpoint #(.TILES(128), .FE_DED(1'b0), .PDM_CLKDIV(CLKDIV), .SEQ_S(1'b1), .SEQ_DWU(4), .SEQ_AP(1'b1)) dut (
      .clk_i(clk), .rst_ni(rst_n), .obi_req_i(req), .obi_rsp_o(rsp), .irq_o(irq), .pdm_clk_o(pdm_clk),
      .pdm_data_i(pdm_data));

  logic [31:0] fe_tiles [8 * 256];
  logic [31:0] tiles [NT * 256];
  logic [31:0] params [640 * 3];
  logic [31:0] seq_meta [22];
  logic [0:0]  bits [NBMAX];
  logic [7:0]  logits_exp [NHMAX * 12];
  logic [31:0] meta [2 + NHMAX];
  logic [15:0] track [NHMAX];
  int          nb, nh, bi = 0, errors = 0;
  bit          mic_on = 1'b0;
  longint unsigned edge_cnt = 0, t_bits_end = 0;
  always @(posedge clk) edge_cnt <= edge_cnt + 1;

  always @(negedge pdm_clk) if (mic_on) begin
    bi = bi + 1;
    pdm_data = (bi < nb) ? bits[bi][0] : 1'b0;
    if (bi == nb) t_bits_end = edge_cnt;
  end

  task automatic tick(); @(posedge clk); #1; endtask

  task automatic obi(input bit we, input logic [31:0] addr, input logic [31:0] wdata, output logic [31:0] rdata);
    req.req = 1'b1; req.we = we; req.be = 4'hF; req.addr = addr; req.wdata = wdata;
    do @(posedge clk); while (!rsp.gnt);
    #1 req.req = 1'b0;
    while (!rsp.rvalid) tick();
    rdata = rsp.rdata;
    tick();
  endtask

  task automatic wr(input logic [31:0] addr, input logic [31:0] d);
    logic [31:0] dummy;
    obi(1'b1, addr, d, dummy);
  endtask

  task automatic rd(input logic [31:0] addr, output logic [31:0] d);
    obi(1'b0, addr, 32'd0, d);
  endtask

  function automatic bit launched(int h);               // the golden gate launches the decision of hop h
    return meta[2 + h - 49][4];
  endfunction
  function automatic bit scheduled(int h);
    return (h >= 49) && ((h - 49) % int'(NET_K) == 0);
  endfunction

  initial begin
    logic [31:0] d, st, hops, hops2, f, nsd;
    int n_launch = 0, n_skip = 0, n_sched = 0, h_next = 49, bad_dec = 0, bad_hop = 0, bad_ap = 0, n_exp_launch = 0;
    longint unsigned t_last = 0;
    req = '0;
    $readmemh("tb/fe_vec/tiles.hex", fe_tiles);
    $readmemh("tb/seq_vec/tiles.hex", tiles);
    $readmemh("tb/seq_vec/params.hex", params);
    $readmemh("tb/seq_vec/meta.hex", seq_meta);
    $readmemh("tb/ap_vec/meta.hex", meta);
    nb = int'(meta[0]); nh = int'(meta[1]);
    $readmemb("tb/ap_vec/bits.hex", bits, 0, nb - 1);
    $readmemh("tb/ap_vec/logits.hex", logits_exp, 0, (nh - 49) * 12 - 1);
    $readmemh("tb/ap_vec/track.hex", track, 0, nh - 1);
    for (int h = 49; h < nh; h++) if (scheduled(h) && launched(h)) n_exp_launch++;
    repeat (4) @(posedge clk);
    #1 rst_n = 1'b1;
    tick();
    for (int t = 0; t < 8; t++)
      for (int i = 0; i < 256; i++) wr(BASE + 32'h2_0000 + (32'(t) << 10) + (32'(i) << 2), fe_tiles[t * 256 + i]);
    for (int t = 0; t < NT; t++)
      for (int i = 0; i < 256; i++) wr(BASE + 32'h2_0000 + (32'(T0 + t) << 10) + (32'(i) << 2), tiles[t * 256 + i]);
    for (int l = 0; l < 4; l++)                         // the depthwise unit's store, then garbage depthwise tiles
      for (int g = 0; g < 10; g++)
        for (int k = 0; k < 9; k++) begin
          logic [55:0] w = '0;
          for (int i = 0; i < 7; i++)
            if (7 * g + i < 64) begin
              logic [31:0] tw = tiles[(4 + 14 * l + g) * 256 + (7 * k + i) * 4 + i / 4];
              w[8 * i +: 8] = tw[8 * (i % 4) +: 8];
            end
          wr(BASE + 32'h6000 + 32'(8 * ((10 * l + g) * 9 + k)), w[31:0]);
          wr(BASE + 32'h6004 + 32'(8 * ((10 * l + g) * 9 + k)), {8'd0, w[55:32]});
        end
    for (int l = 0; l < 4; l++)
      for (int g = 0; g < 10; g++) begin
        wr(BASE + 32'hD0, 32'h1 | (32'(T0 + 4 + 14 * l + g) << 16));   // NOR: erase the tile before rewriting it
        for (int i = 0; i < 256; i++)
          wr(BASE + 32'h2_0000 + (32'(T0 + 4 + 14 * l + g) << 10) + (32'(i) << 2), 32'h5A3C_96E1 ^ (32'(i) * 32'h9E37_79B1));
      end
    for (int e = 0; e < 640; e++)
      for (int fi = 0; fi < 3; fi++) wr(BASE + 32'h8000 + (32'(e) << 4) + (32'(fi) << 2), params[e * 3 + fi]);
    wr(BASE + 32'h28, seq_meta[1]);
    wr(BASE + 32'h08, 32'h8);                           // IRQ_EN: decisions only
    wr(BASE + 32'hC0, 32'(APC));                         // AP_CTRL, after every weight and parameter write
    rd(BASE + 32'hC0, d);
    if (d !== 32'(APC)) begin $display("ERROR: AP_CTRL reads %h", d); errors++; end
    pdm_data = bits[0][0];
    mic_on = 1'b1;
    wr(BASE + 32'h34, 32'h3 | (32'(T0) << 8) | (32'(NET_K - 1) << 16));
    $display("AP live path: AP_CTRL = %0d, k = %0d, PDM clock = clk / %0d: %0d hops, %0d launched decisions expected",
             APC, NET_K, CLKDIV, nh, n_exp_launch);

    while (n_launch < n_exp_launch) begin
      int bl = 0;
      while (h_next < nh && !(scheduled(h_next) && launched(h_next))) begin   // skipped decisions on the way
        if (scheduled(h_next)) n_skip++;
        h_next++;
      end
      n_sched = n_launch + n_skip + 1;
      while (!irq) tick();
      rd(BASE + 32'h3C, hops);
      rd(BASE + 32'h38, st);
      rd(BASE + 32'hCC, f);
      rd(BASE + 32'hC8, nsd);
      rd(BASE + 32'h3C, hops2);
      if (hops !== 32'(h_next + 1) || hops2 !== hops) begin
        if (bad_hop < 5) $display("DECISION %0d: at %0d (%0d) hops, expected the decision of hop %0d", n_launch, hops, hops2, h_next);
        bad_hop++;
      end
      for (int n = 0; n < 12; n++) begin
        rd(BASE + 32'h5000 + 32'(4 * n), d);
        if (d !== {{24{logits_exp[12 * (h_next - 49) + n][7]}}, logits_exp[12 * (h_next - 49) + n]}) bl++;
      end
      if (st[7:4] != meta[2 + h_next - 49][3:0]) bl++;
      if (st[2]) begin $display("ERROR: overrun at hop %0d", h_next); errors++; end
      if (bl) begin
        if (bad_dec < 5) $display("DECISION hop %0d: %0d logit/class errors", h_next, bl);
        bad_dec++;
      end
      if (st[31:16] != 16'(n_launch + 1) || nsd[15:0] != 16'(n_skip) || f[15:0] != track[h_next] ||
          32'(st[31:16]) + nsd != 32'(n_sched)) begin
        if (bad_ap < 8) $display("DECISION hop %0d: count %0d (exp %0d), AP_NSKIP_D %0d (exp %0d), AP_F %0d (exp %0d)",
                                 h_next, st[31:16], n_launch + 1, nsd, n_skip, f, track[h_next]);
        bad_ap++;
      end
      wr(BASE + 32'h38, 32'h2);                         // clear the decision
      t_last = edge_cnt;
      n_launch++;
      h_next++;
    end
    for (int h = h_next; h < nh; h++) if (scheduled(h)) n_skip++;   // the stream ends with skips
    rd(BASE + 32'h3C, hops);
    while (hops < 32'(nh) || t_bits_end == 0) begin
      repeat (200) tick();
      if (irq) begin $display("ERROR: an extra decision interrupt (a skipped decision?) at %0d hops", hops); errors++; break; end
      rd(BASE + 32'h3C, hops);
    end
    // the last hop's processing ends (<= 80,212 cycles after its end), with no decision; then the audio path stops,
    // before the hop after the stream ends (a hop is 20,480 CLKDIV cycles: 81,920 at 4.096 MHz)
    repeat ((20480 * int'(CLKDIV) - 900 < 100000) ? 20480 * int'(CLKDIV) - 900 : 100000) begin
      tick();
      if (irq) begin $display("ERROR: an extra decision interrupt at the end"); errors++; break; end
    end
    rd(BASE + 32'hC4, d);
    if (d[15:0] != 16'(n_skip)) begin $display("ERROR: AP_NSKIP %0d, expected %0d", d, n_skip); errors++; end
    rd(BASE + 32'h38, st);
    if (st[31:16] != 16'(n_exp_launch)) begin $display("ERROR: %0d decisions counted, expected %0d", st[31:16], n_exp_launch); errors++; end
    if (st[2]) begin $display("ERROR: overrun"); errors++; end
    wr(BASE + 32'h34, 32'h0);
    mic_on = 1'b0;
    errors += bad_dec + bad_hop + bad_ap;
    $display("decisions: %0d launched (%0d wrong, %0d at a wrong hop, %0d with wrong AP state), %0d skipped; %0d hops; last decision at cycle %0d",
             n_launch, bad_dec, bad_hop, bad_ap, n_skip, hops, t_last);
    $display("RESULT: %0d errors", errors);
    if (errors == 0) $display("PASS"); else $display("FAIL");
    $finish;
  end

  initial begin
    #6s $display("TIMEOUT"); $display("FAIL"); $finish;
  end

`include "ap_pd_sim.svh"
endmodule

// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
//
// cim_endpoint: OBI slave wrapper of cim_engine for X-HEEP, with a hardware MFCC front-end and a
// network layer sequencer next to the CPU port. The CPU loads weights, writes inputs and starts
// passes (R2), writes audio samples and lets the front-end compute lraw of a frame (R5a), or
// writes the int8 features and lets the sequencer run the DS-CNN to a class (R6b). FE_DED selects
// the front-end: 0 = cim_fe, which runs its matrix steps on the engine; 1 = mfcc_ded (baseline
// B3), a dedicated radix-2 front-end that leaves the engine to the CPU or the sequencer.
//
// Address map (offset = addr[17:0], 256 KiB window, 32-bit word accesses only):
//   0x0_0000 CTRL      W  [31] go, [16] accum, [12:8] xbits, [6:0] tile. A go write is held
//                         (no grant) until the engine is ready, so back-to-back passes need no polling.
//   0x0_0004 STATUS    R  [0] ready, [1] done (sticky, W1C, also cleared by go), [2] irq pending
//   0x0_0008 IRQ_EN    RW [0] irq_o while STATUS.done, [1] while FE_STATUS.done, [2] while SEQ_STATUS.done,
//                         [3] while AUD_STATUS.pending
//   0x0_000C DONE_CNT  R  number of completed CPU passes (front-end passes are not counted)
//   0x0_0010 FE_CTRL   W  [31] go, [9:0] ring index of the frame's first sample. Held until the
//                         engine has no pass in flight; the frame is samples base .. base+479.
//   0x0_0014 FE_STATUS R  [0] busy, [1] done (sticky, W1C, also cleared by a front-end go)
//   0x0_0018 CYCLES    R  free-running clock-cycle counter (wall time; the CPU's mcycle can stop)
//   0x0_0020 SEQ_CTRL  W  [31] go, [30] window path first (R5b), [29] window path only, [28] new
//                         frame (copy the front-end's lraw), [27:24] stop (0: whole network, s: after
//                         layer s - 1), [23] stream reset, [21:16] FEAT row of frame 0, [6:0] first
//                         network tile. Held until no engine pass is in flight and cim_fe is idle
//                         (with [28], until no front-end runs). Reads back the last go word.
//   0x0_0024 SEQ_STATUS R [0] busy, [1] done (sticky, W1C, also cleared by go), [2] error (a result
//                         was lost), [7:4] class (argmax of the logits), [11:8] layer, [12] the last
//                         window path recomputed all 49 frames
//   0x0_0028 SEQ_ZP    RW [7:0] conv1 input zero point, [15:8] activation zp, [23:16] logits zp
//   0x0_002C SEQ_LMX   R  log2fix16 of the window maximum (Q16), from the last window path
//   0x0_0030 SEQ_WMAX  R  window maximum (signed), from the last window path
//   0x0_0034 AUD_CTRL  RW live audio path (R7, cim_audio): [0] enable (a 0 -> 1 starts a stream:
//                         PDM microphone -> 16 kHz ring -> front-end -> window path -> network per
//                         hop, without the CPU), [1] run the network on full windows, [14:8] first
//                         network tile, [19:16] k - 1: the network and its decision every k hops
//                         (front-end and window path still every hop). While enabled, CPU front-end
//                         and sequencer gos and SAMPLES writes are ignored.
//   0x0_0038 AUD_STATUS R [0] enabled, [1] decision pending (sticky, W1C), [2] overrun (sticky, W1C),
//                         [7:4] class of the last decision, [31:16] decisions since the start
//   0x0_003C AUD_HOPS  R  hops since the start
//   0x0_0040 RES_LO    R  16 words: bits [31:0] of the latched results of the last CPU pass
//   0x0_0080 RES_HI    R  16 words: bits [47:32], sign-extended
//   0x0_00C0 AP_CTRL   RW SEQ_AP only (HopCIM-AP, docs/HOPCIM_AP_GATES.md): [0] level gate on the live path's
//                         scheduled decisions, [1] power-domain control; 0 at reset (= D4)
//   0x0_00C4 AP_NSKIP  R  skipped decisions since the stream start
//   0x0_00C8 AP_NSKIP_D R AP_NSKIP at the last launched decision
//   0x0_00CC AP_F      R  the level tracker F (threshold = 2.5 F)
//   NOR-flash branch, version 2 (docs/nor/NOR2_DESIGN.md): the CIM weights and the DW store are NOR-flash PIM arrays
//   with SECDED ECC per page
//   0x0_00D0 NOR_CTRL  W  [0] erase engine tile [16+:TW], [1] erase every engine tile, [2] erase the DW store,
//                         [3] clear the verify errors and the ECC flags; held while a flash is busy or a unit runs
//   0x0_00D4 NOR_STATUS R [0] engine flash ready, [1] engine verify error, [2] DW store ready, [3] DW verify error,
//                         [4] engine corrected read, [5] engine uncorrectable read, [6] DW corrected, [7] DW
//                         uncorrectable (sticky)
//   0x0_00D8 NOR_ESENSE R engine page reads  0x0DC NOR_EPULSE R engine program operations  0x0E0 NOR_EFAIL R failures
//   0x0_00E4 NOR_DSENSE R DW store reads     0x0E8 NOR_DPULSE R DW program operations      0x0EC NOR_DFAIL R failures
//   0x0_00F0 NOR_ECE   R engine corrected reads   0x0F4 NOR_EUE R engine uncorrectable reads
//   0x0_00F8 NOR_DCE   R DW corrected reads       0x0FC NOR_DUE R DW uncorrectable reads
//   WEIGHTS and DWSTORE writes are program requests (a read-modify-write of the page): held until their flash is
//   ready (13 cycles each at the defaults). Unit starts (CPU and live audio) are held while either flash programs or
//   erases.
//   0x0_1000 X         W  64 words: input x[r] = wdata[23:0] (word r)
//   0x0_2000 SAMPLES   RW 1024 words: audio ring, sample i = wdata[15:0] (word i); reads (sign-extended)
//                         are held while a front-end runs
//   0x0_3000 LRAW      R  40 words: lraw of the last front-end frame (0x8000_0000 = exact zero)
//   0x0_4000 FEAT      RW int8 features: row r (0..48) = off[9:4], word w = off[3:2] holds bytes
//                         4w .. 4w+3 of the row (10 per row)
//   0x0_5000 LOGITS    R  12 words: int8 logits of the last full run, sign-extended
//   0x0_6000 DWSTORE   W  SEQ_DWU only: the digital depthwise unit's weight store, word w (0..359) bits [31:0]
//                         at 0x6000 + 8w, bits [55:32] at 0x6004 + 8w (docs/DWU_GATES.md)
//   0x0_7000 NET2      RW SEQ_NET2 only (cim_gseq, docs/NET2_GATES.md): 0x7000 + 32 op + 4 w: record word w (0..7) of operation op (0..15);
//                         0x7200 NET_CTRL W [31] go, [3:0] number of operations (held like SEQ_CTRL); 0x7204 NET_STATUS
//                         R [0] busy, [1] done (sticky, W1C, also cleared by go), [2] result lost, [7:4] class; 0x7208 NET_DBG RW
//                         [0] ACT reads come from cim_gseq (0x1_0000: byte offset {bank, word, byte}, 4 bytes per read)
//                         0x720C NET_BANK RW SEQ_DENSE only: [1:0] CPU address bank b: WEIGHTS writes and CTRL go to tile 128 b + t, NPARAMS
//                         writes to entry 512 b + e. With NET_DBG [0] set, ACT writes go to cim_gseq (a word at its high half)
//   0x0_C000 NPARAMS   W  SEQ_NET2 only: entry 64 L + c = off[13:4], field off[3:2] (0..639, as PARAMS)
//   0x0_F000 NIMG      W  SEQ_NET2 only: pixel y 32 + x = off[11:2], [23:0] = channels 0, 1, 2
//   0x0_8000 PARAMS    W  entry 64 L + c = off[13:4], field off[3:2]: 0 bias, 1 qm, 2 e = -shift
//   0x1_0000 ACT       R  debug: activation of buffer off[15], position off[14:8], channel off[7:2]
//   0x2_0000 WEIGHTS   W  128 KiB: tile = off[16:10], row = off[9:4], word = off[3:2]; 4 int8 per word
// X and WEIGHTS writes are held for 10 cycles after a pass starts (the engine reads them then).
// While cim_fe runs, CPU go, X and WEIGHTS writes are held; SAMPLES writes and all reads are
// served (the front-end reads only the 480 samples of its frame). cim_fe uses tiles 0..5.
// While the sequencer runs, CPU go, X, WEIGHTS, FEAT, PARAMS and DWSTORE writes, ACT, FEAT and LRAW reads
// and (with cim_fe) a front-end go are held; it overwrites both X banks. mfcc_ded (FE_DED) may run
// meanwhile. Every SAMPLES write also updates the hop maximum, which a window path takes (R5b).

module cim_endpoint
  import xheep_obi_pkg::*;
#(
    parameter int unsigned TILES  = 128,
    parameter bit          FE_DED = 1'b0,
    parameter int unsigned PDM_CLKDIV = 15,            // PDM clock = clk / 15 (1.024 MHz at 15.36 MHz)
    parameter bit          SEQ_S  = 1'b0,              // baseline S in the sequencer: sign-gated requantisation,
                                                       //   a second requantisation lane, no L8 write to ACT
    parameter bit          SEQ_B1 = 1'b0,              // with SEQ_S: StreamFuse B in block 1 (docs/STREAMFUSE_B1.md)
    parameter int unsigned SEQ_DWU = 0,                // with SEQ_S: digital depthwise unit, 1 = L1, 4 = every
                                                       //   depthwise layer (docs/DWU_GATES.md)
    parameter bit          SEQ_NET2 = 1'b0,            // second network: ResNet8 on cim_gseq (docs/NET2_GATES.md)
    parameter bit          SEQ_DENSE = 1'b0,           // with SEQ_NET2: fully connected layers on cim_gseq (docs/AD_GATES.md)
    parameter bit          SEQ_GCONV = 1'b0,           // with SEQ_DENSE: cim_gseq's general convolution mode (docs/NET5_DESIGN.md)
    parameter bit          SEQ_AP = 1'b0,              // with SEQ_DWU = 4: HopCIM-AP (docs/HOPCIM_AP_GATES.md)
    parameter int unsigned AP_W   = 64                 // HopCIM-AP: wake lead of a power domain, cycles (2..64)
) (
    input  logic           clk_i,
    input  logic           rst_ni,
    // word accesses only (be ignored); the region is decoded upstream (addr[31:18] ignored)
    /* verilator lint_off UNUSEDSIGNAL */
    input  xheep_obi_req_t obi_req_i,
    /* verilator lint_on UNUSEDSIGNAL */
    output xheep_obi_rsp_t obi_rsp_o,
    output logic           irq_o,
    // on-board PDM microphone (R7; tie pdm_data_i low and leave pdm_clk_o open if unused)
    output logic           pdm_clk_o,
    input  logic           pdm_data_i
);

  localparam int unsigned TW = $clog2(TILES);

  // ------------------------------------------------------------------ decode
  logic [17:0] off;
  logic        is_w, is_x, is_reg, is_samp, is_lraw, is_feat, is_logit, is_prm, is_act, is_dws, is_nreg, is_nprm, is_nimg;
  assign off      = obi_req_i.addr[17:0];
  assign is_w     = off[17];
  assign is_x     = (off[17:12] == 6'h01);
  assign is_samp  = (off[17:12] == 6'h02);
  assign is_lraw  = (off[17:8] == 10'h030);
  assign is_reg   = (off[17:8] == 10'h000);
  assign is_feat  = (off[17:12] == 6'h04);
  assign is_logit = (off[17:12] == 6'h05);
  assign is_prm   = (off[17:14] == 4'b0010);
  assign is_act   = (off[17:16] == 2'b01);
  assign is_dws   = (off[17:12] == 6'h06);
  assign is_nreg  = SEQ_NET2 && (off[17:10] == 8'h1C);     // 0x7000
  assign is_nprm  = SEQ_NET2 && (off[17:14] == 4'b0011) && (off[13:12] != 2'b11);
  assign is_nimg  = SEQ_NET2 && (off[17:12] == 6'h0F);

  logic wr, go, fe_go, seq_go, net_go, data_wr, seq_mem, samp_rd, gnt;
  logic nor_wr, nor_idle, eng_w_rdy, eng_verr, dws_rdy, dws_verr;  // NOR
  logic eng_ce, eng_ue, dws_ce, dws_ue;
  logic [31:0] eng_ncnt [7], dws_ncnt [7];
  assign nor_idle = eng_w_rdy && dws_rdy;
  logic gs_busy, gs_done, gs_err, gs_dbg;
  logic [1:0]    nbank;                                // SEQ_DENSE: CPU address bank (tiles 128 b .., parameter entries 512 b ..)
  logic [TW-1:0] cpu_wtile, cpu_ptile;                 // tile of a WEIGHTS write, of a CTRL go
  if (TW > 7) begin : g_bank
    assign cpu_wtile = TW'({nbank, off[16:10]});
    assign cpu_ptile = TW'({nbank, obi_req_i.wdata[6:0]});
  end else begin : g_no_bank
    assign cpu_wtile = off[10+TW-1:10];
    assign cpu_ptile = obi_req_i.wdata[TW-1:0];
  end
  // live audio path (R7): AUD_CTRL and cim_audio's outputs
  logic [14:0]   aud_ctrl;
  logic [3:0]    aud_net_km1;
  logic          aud_en, aud_fe_go, aud_seq_go, aud_ring_we, aud_pend, aud_ovr;
  logic [9:0]    aud_fe_base, aud_ring_addr;
  logic [15:0]   aud_ring_data, aud_bmax, aud_ndec;
  logic [31:0]   aud_seq_word, aud_nhop;
  /* verilator lint_off UNUSEDSIGNAL */
  logic [31:0]   seq_cfg;                              // SEQ_CTRL word of a start (CPU or audio path)
  /* verilator lint_on UNUSEDSIGNAL */
  logic [3:0]    aud_class;
  assign aud_en = aud_ctrl[0];
  // HopCIM-AP
  logic [1:0]    ap_ctrl;
  logic [16:0]   aud_ap_g;
  logic [15:0]   aud_ap_f, aud_nskip, aud_nskip_d;
  logic          seq_ap_skip, seq_net_req, aud_fe_req, aud_seq_req;
  // power domains (AP_CTRL[1]): 0 PD_FE, 1 PD_CIM, 2 PD_SEQ, 3 PD_ACT and PD_DWU (same requests and releases).
  // A request that finds a domain off turns it on; it is ready W cycles later; a unit starts only when every domain
  // it uses is ready. Releases: PD_FE at front-end done, PD_SEQ and PD_ACT/PD_DWU at sequencer done, PD_CIM when
  // neither the front-end nor the sequencer is busy or requested. With AP_CTRL[1] = 0 every domain counts as on.
  localparam int D_FE = 0, D_CIM = 1, D_SEQ = 2, D_AD = 3;
  logic          dom_en, rdy_fe_all, rdy_seq_all, rdy_net, rdy_cpu_seq;
  logic [3:0]    d_on, d_req, d_rel, d_rdy;
  /* verilator lint_off UNUSEDSIGNAL */
  logic [3:0]    pon;                                  // a domain is powered (PD_SIM, bench monitor)
  /* verilator lint_on UNUSEDSIGNAL */
  logic [5:0]    d_cnt [4];
  logic          rst_fe_n, rst_cim_n, rst_seq_n, rst_dwu_n;
  logic eng_ready, eng_done, eng_busy, fe_busy, fe_done, fe_owns, seq_busy;
  logic sq_busy;                                       // a layer sequencer owns the engine (cim_seq or cim_gseq)
  assign sq_busy = seq_busy || gs_busy;
  assign fe_owns = fe_busy && !FE_DED;                 // the front-end drives the engine
  logic [3:0] lock;                                    // cycles left in which X/W writes are held
  assign wr      = obi_req_i.req && obi_req_i.we;
  assign go      = wr && is_reg && (off[7:0] == 8'h00) && obi_req_i.wdata[31];
  assign fe_go   = wr && is_reg && (off[7:0] == 8'h10) && obi_req_i.wdata[31];
  assign seq_go  = wr && is_reg && (off[7:0] == 8'h20) && obi_req_i.wdata[31];
  assign net_go  = wr && is_nreg && (off[9:0] == 10'h200) && obi_req_i.wdata[31];
  assign nor_wr  = wr && is_reg && (off[7:0] == 8'hD0);
  assign data_wr = wr && (is_x || is_w);
  assign seq_mem = obi_req_i.req && (obi_req_i.we ? (is_feat || is_prm || is_dws || is_nreg || is_nprm || is_nimg || (SEQ_DENSE && is_act)) :
                                                      (is_act || is_feat || is_lraw));
  assign samp_rd = obi_req_i.req && !obi_req_i.we && is_samp;
  always_comb begin
    if (go)           gnt = obi_req_i.req && eng_ready && !fe_owns && !sq_busy;
    else if (fe_go)   gnt = obi_req_i.req && !fe_busy && (FE_DED || (!eng_busy && !sq_busy)) && rdy_fe_all && nor_idle;
    else if (seq_go)  gnt = obi_req_i.req && !sq_busy && !fe_owns && !eng_busy &&
                            !(obi_req_i.wdata[28] && fe_busy) && rdy_cpu_seq && nor_idle;
    else if (net_go)  gnt = obi_req_i.req && !sq_busy && !fe_owns && !eng_busy && nor_idle;
    else if (nor_wr)  gnt = obi_req_i.req && nor_idle && !fe_busy && !sq_busy && !eng_busy;
    else if (data_wr) gnt = obi_req_i.req && (lock == 4'd0) && !fe_owns && !sq_busy && (!is_w || eng_w_rdy);
    else if (seq_mem) gnt = obi_req_i.req && !sq_busy && !(obi_req_i.we && is_dws && !dws_rdy);
    else if (samp_rd) gnt = obi_req_i.req && !fe_busy;  // the ring's read port is the front-end's
    else              gnt = obi_req_i.req;
  end

  // ------------------------------------------------------------------ audio ring
  (* ram_style = "block" *) logic [15:0] ring [1024];
  logic [9:0]  samp_addr;                              // the front-end's read address
  logic [15:0] samp_q;
  logic        ring_we;                                // one write port: the microphone or the CPU (two
  logic [9:0]  ring_wa;                                // write statements would be two ports, and the
  logic [15:0] ring_wd;                                // ring would no longer fit a block RAM)
  assign ring_we = aud_en ? aud_ring_we : (gnt && wr && is_samp);
  assign ring_wa = aud_en ? aud_ring_addr : off[11:2];
  assign ring_wd = aud_en ? aud_ring_data : obi_req_i.wdata[15:0];
  always_ff @(posedge clk_i) begin
    if (ring_we) ring[ring_wa] <= ring_wd;
    samp_q <= ring[fe_busy ? samp_addr : off[11:2]];
  end

  // ------------------------------------------------------------------ front-end
  logic          fe_x_we, fe_pass, fe_accum;
  logic [5:0]    fe_x_idx;
  logic [23:0]   fe_x_data;
  logic [TW-1:0] fe_tile;
  logic [4:0]    fe_xbits;
  logic [31:0]   lraw_rdata;
  logic          seq_lraw_rd;                          // the sequencer copies the front-end's lraw (R5b)
  logic [5:0]    seq_lraw_addr;
  logic signed [47:0] res [16];

  if (FE_DED) begin : g_fe_ded
    mfcc_ded i_fe (
        .clk_i,
        .rst_ni     (rst_fe_n),
        .start_i    ((gnt && fe_go && !aud_en) || aud_fe_go),
        .base_i     (aud_fe_go ? aud_fe_base : obi_req_i.wdata[9:0]),
        .busy_o     (fe_busy),
        .done_o     (fe_done),
        .samp_addr_o(samp_addr),
        .samp_i     (signed'(samp_q)),
        .lraw_addr_i(seq_lraw_rd ? seq_lraw_addr : off[7:2]),
        .lraw_o     (lraw_rdata)
    );
    assign fe_x_we   = 1'b0;
    assign fe_x_idx  = '0;
    assign fe_x_data = '0;
    assign fe_pass   = 1'b0;
    assign fe_tile   = '0;
    assign fe_xbits  = '0;
    assign fe_accum  = 1'b0;
  end else begin : g_fe_cim
    cim_fe #(.TW(TW)) i_fe (
        .clk_i,
        .rst_ni     (rst_fe_n),
        .start_i    ((gnt && fe_go && !aud_en) || aud_fe_go),
        .base_i     (aud_fe_go ? aud_fe_base : obi_req_i.wdata[9:0]),
        .busy_o     (fe_busy),
        .done_o     (fe_done),
        .samp_addr_o(samp_addr),
        .samp_i     (signed'(samp_q)),
        .x_we_o     (fe_x_we),
        .x_idx_o    (fe_x_idx),
        .x_data_o   (fe_x_data),
        .go_o       (fe_pass),
        .tile_o     (fe_tile),
        .xbits_o    (fe_xbits),
        .accum_o    (fe_accum),
        .eng_ready_i(eng_ready),
        .eng_done_i (eng_done),
        .res_i      (res),
        .lraw_addr_i(seq_lraw_rd ? seq_lraw_addr : off[7:2]),
        .lraw_o     (lraw_rdata)
    );
  end

  // ------------------------------------------------------------------ layer sequencer
  logic          seq_done, seq_err, seq_xw_we, seq_xw_bank, seq_pass, seq_xbank;
  logic          seq_wp_all, seq_bmax_take;
  logic [3:0]    seq_layer, seq_class;
  logic [4:0]    seq_xbits;
  logic [19:0]   seq_lmx;
  logic [15:0]   seq_wmax, blk_max;
  logic [31:0]   feat_rdata;
  logic [5:0]    seq_xw_row;
  logic [7:0]    seq_xw_mask, act_rdata, logit_rdata;
  logic [23:0]   seq_xw_data [8];
  logic [TW-1:0] seq_tile;
  logic [31:0]   seq_zp;

  // ------------------------------------------------------------------ live audio path (R7)
  assign seq_cfg = aud_seq_go ? aud_seq_word : obi_req_i.wdata;
  cim_audio #(.TW(TW), .CLKDIV(PDM_CLKDIV), .AP(SEQ_AP)) i_audio (
      .clk_i,
      .rst_ni,
      .en_i       (aud_en),
      .net_i      (aud_ctrl[1]),
      .net_km1_i  (aud_net_km1),
      .tbase_i    (TW'(aud_ctrl[14:8])),
      .pdm_clk_o,
      .pdm_data_i,
      .ring_we_o  (aud_ring_we),
      .ring_addr_o(aud_ring_addr),
      .ring_data_o(aud_ring_data),
      .bmax_o     (aud_bmax),
      .fe_ok_i    (!fe_busy && (FE_DED || (!eng_busy && !sq_busy)) && rdy_fe_all && nor_idle),
      .fe_done_i  (fe_done),
      .fe_go_o    (aud_fe_go),
      .fe_base_o  (aud_fe_base),
      .seq_ok_i   (!sq_busy && !fe_busy && !eng_busy && rdy_seq_all && nor_idle),
      .seq_done_i (seq_done),
      .seq_class_i(seq_class),
      .seq_go_o   (aud_seq_go),
      .seq_word_o (aud_seq_word),
      .clr_pend_i (gnt && wr && is_reg && (off[7:0] == 8'h38) && obi_req_i.wdata[1]),
      .clr_ovr_i  (gnt && wr && is_reg && (off[7:0] == 8'h38) && obi_req_i.wdata[2]),
      .pend_o     (aud_pend),
      .ovr_o      (aud_ovr),
      .class_o    (aud_class),
      .ndec_o     (aud_ndec),
      .nhop_o     (aud_nhop),
      .seq_skip_i (seq_ap_skip),
      .ap_g_o     (aud_ap_g),
      .ap_f_o     (aud_ap_f),
      .nskip_o    (aud_nskip),
      .nskip_d_o  (aud_nskip_d),
      .fe_req_o   (aud_fe_req),
      .seq_req_o  (aud_seq_req)
  );

  cim_seq #(.TW(TW), .XB(24), .RQ_SG(SEQ_S), .RQ_2L(SEQ_S), .NO_L8A(SEQ_S), .FUSE1(SEQ_S && SEQ_B1),
            .DWU(SEQ_S ? SEQ_DWU : 0), .AP(SEQ_AP)) i_seq (
      .clk_i,
      .rst_ni,
      .rst_seq_ni  (rst_seq_n),
      .rst_dwu_ni  (rst_dwu_n),
      .start_i     ((gnt && seq_go && !aud_en) || aud_seq_go),
      .tbase_i     (TW'(seq_cfg[6:0])),
      .stop_i      (seq_cfg[27:24]),
      .frow_i      (seq_cfg[21:16]),
      .zin0_i      (seq_zp[7:0]),
      .zact_i      (seq_zp[15:8]),
      .zfc_i       (seq_zp[23:16]),
      .busy_o      (seq_busy),
      .done_o      (seq_done),
      .err_o       (seq_err),
      .layer_o     (seq_layer),
      .class_o     (seq_class),
      .wp_i        (seq_cfg[30]),
      .wp_only_i   (seq_cfg[29]),
      .wp_frame_i  (seq_cfg[28]),
      .wp_reset_i  (seq_cfg[23]),
      .ap_i        (aud_seq_go && ap_ctrl[0]),
      .ap_g_i      (aud_ap_g),
      .ap_skip_o   (seq_ap_skip),
      .net_rdy_i   (rdy_net),
      .net_req_o   (seq_net_req),
      .wp_all_o    (seq_wp_all),
      .lmx_o       (seq_lmx),
      .wmax_o      (seq_wmax),
      .bmax_i      (aud_en ? aud_bmax : blk_max),
      .bmax_take_o (seq_bmax_take),
      .lraw_rd_o   (seq_lraw_rd),
      .lraw_addr_o (seq_lraw_addr),
      .lraw_i      (lraw_rdata),
      .feat_we_i   (gnt && wr && is_feat),
      .feat_addr_i (off[9:2]),
      .feat_data_i (obi_req_i.wdata),
      .prm_we_i    (gnt && wr && is_prm),
      .prm_addr_i  (off[13:4]),
      .prm_field_i (off[3:2]),
      .prm_data_i  (obi_req_i.wdata),
      .dws_we_i    (gnt && wr && is_dws),
      .dws_word_i  (off[11:3]),
      .dws_half_i  (off[2]),
      .dws_data_i  (obi_req_i.wdata),
      .dws_er_i    (gnt && nor_wr && obi_req_i.wdata[2]),
      .dws_clr_i   (gnt && nor_wr && obi_req_i.wdata[3]),
      .dws_rdy_o   (dws_rdy),
      .dws_verr_o  (dws_verr),
      .dws_ce_o    (dws_ce),
      .dws_ue_o    (dws_ue),
      .dws_cnt_o   (dws_ncnt),
      .feat_rdata_o(feat_rdata),
      .act_re_i    (gnt && !obi_req_i.we && is_act),
      .act_buf_i   (off[15]),
      .act_pos_i   (off[14:8]),
      .act_ch_i    (off[7:2]),
      .act_rdata_o (act_rdata),
      .logit_addr_i(off[5:2]),
      .logit_o     (logit_rdata),
      .xw_we_o     (seq_xw_we),
      .xw_bank_o   (seq_xw_bank),
      .xw_row_o    (seq_xw_row),
      .xw_mask_o   (seq_xw_mask),
      .xw_data_o   (seq_xw_data),
      .go_o        (seq_pass),
      .tile_o      (seq_tile),
      .xbank_o     (seq_xbank),
      .xbits_o     (seq_xbits),
      .eng_ready_i (eng_ready),
      .eng_done_i  (eng_done),
      .res_i       (res)
  );

  // ------------------------------------------------------------------ second network (cim_gseq)
  logic          gs_xw_we, gs_xw_bank, gs_pass, gs_xbank, gs_accum;
  logic [5:0]    gs_xw_row;
  logic [7:0]    gs_xw_mask;
  logic [23:0]   gs_xw_data [8];
  logic [TW-1:0] gs_tile;
  logic [4:0]    gs_xbits;
  logic [3:0]    gs_class;
  logic [31:0]   gs_dbg_rdata;
  logic [7:0]    gs_logit;
  if (SEQ_NET2) begin : g_net2
    localparam int unsigned PW = SEQ_DENSE ? 11 : 10;
    logic [PW-1:0] nprm_addr;
    assign nprm_addr = SEQ_DENSE ? PW'({nbank, 9'd0}) + PW'(off[13:4]) : PW'(off[13:4]);
    cim_gseq #(.TW(TW), .XB(24), .DENSE(SEQ_DENSE), .GCONV(SEQ_GCONV)) i_gseq (
        .clk_i,
        .rst_ni,
        .start_i     (gnt && net_go),
        .nops_i      (obi_req_i.wdata[3:0]),
        .busy_o      (gs_busy),
        .done_o      (gs_done),
        .err_o       (gs_err),
        .class_o     (gs_class),
        .dsc_we_i    (gnt && wr && is_nreg && (off[9] == 1'b0)),
        .dsc_addr_i  (off[8:2]),
        .dsc_data_i  (obi_req_i.wdata),
        .prm_we_i    (gnt && wr && is_nprm),
        .prm_addr_i  (nprm_addr),
        .prm_field_i (off[3:2]),
        .prm_data_i  (obi_req_i.wdata),
        .img_we_i    (gnt && wr && is_nimg),
        .img_addr_i  (off[11:2]),
        .img_data_i  (obi_req_i.wdata[23:0]),
        .dbg_re_i    (gnt && !obi_req_i.we && is_act && gs_dbg),
        .dbg_addr_i  ({off[15:14], off[13:3], off[2]}),
        .dbg_rdata_o (gs_dbg_rdata),
        .act_we_i    (SEQ_DENSE && gnt && wr && is_act && gs_dbg),
        .act_wdata_i (obi_req_i.wdata),
        .logit_addr_i(off[5:2]),
        .logit_o     (gs_logit),
        .xw_we_o     (gs_xw_we),
        .xw_bank_o   (gs_xw_bank),
        .xw_row_o    (gs_xw_row),
        .xw_mask_o   (gs_xw_mask),
        .xw_data_o   (gs_xw_data),
        .go_o        (gs_pass),
        .tile_o      (gs_tile),
        .accum_o     (gs_accum),
        .xbank_o     (gs_xbank),
        .xbits_o     (gs_xbits),
        .eng_ready_i (eng_ready),
        .eng_done_i  (eng_done),
        .res_i       (res)
    );
  end else begin : g_no_net2
    assign gs_busy = 1'b0;  assign gs_done = 1'b0;  assign gs_err = 1'b0;  assign gs_class = '0;
    assign gs_dbg_rdata = '0;  assign gs_logit = '0;
    assign gs_xw_we = 1'b0;  assign gs_xw_bank = 1'b0;  assign gs_xw_row = '0;  assign gs_xw_mask = '0;
    assign gs_pass = 1'b0;  assign gs_tile = '0;  assign gs_accum = 1'b0;  assign gs_xbank = 1'b0;  assign gs_xbits = '0;
    always_comb for (int l = 0; l < 8; l++) gs_xw_data[l] = '0;
  end

  logic [23:0] eng_xw_data [8];
  always_comb for (int l = 0; l < 8; l++) eng_xw_data[l] = gs_busy ? gs_xw_data[l] : seq_xw_data[l];

  // ------------------------------------------------------------------ engine (CPU, front-end or sequencer)
  cim_engine #(.TILES(TILES), .XB(24), .ACCW(48)) i_engine (
      .clk_i,
      .rst_ni   (rst_cim_n),
      .w_we_i   (gnt && wr && is_w),
      .w_tile_i (cpu_wtile),
      .w_row_i  (off[9:4]),
      .w_word_i (off[3:2]),
      .w_data_i (obi_req_i.wdata),
      .w_rdy_o  (eng_w_rdy),
      .nor_er_i (gnt && nor_wr && (obi_req_i.wdata[0] || obi_req_i.wdata[1])),
      .nor_er_all_i (obi_req_i.wdata[1]),
      .nor_er_tile_i(obi_req_i.wdata[16 +: TW]),
      .nor_clr_i(gnt && nor_wr && obi_req_i.wdata[3]),
      .nor_verr_o(eng_verr),
      .nor_ce_o(eng_ce),
      .nor_ue_o(eng_ue),
      .nor_cnt_o(eng_ncnt),
      .x_we_i   (fe_owns ? fe_x_we : (gnt && wr && is_x)),
      .x_idx_i  (fe_owns ? fe_x_idx : off[7:2]),
      .x_data_i (fe_owns ? fe_x_data : obi_req_i.wdata[23:0]),
      .xw_we_i  (gs_busy ? gs_xw_we : seq_xw_we),
      .xw_bank_i(gs_busy ? gs_xw_bank : seq_xw_bank),
      .xw_row_i (gs_busy ? gs_xw_row : seq_xw_row),
      .xw_mask_i(gs_busy ? gs_xw_mask : seq_xw_mask),
      .xw_data_i(eng_xw_data),
      .start_i  (gs_busy ? gs_pass : (seq_busy ? seq_pass : (fe_owns ? fe_pass : (gnt && go)))),
      .tile_i   (gs_busy ? gs_tile : (seq_busy ? seq_tile : (fe_owns ? fe_tile : cpu_ptile))),
      .xbits_i  (gs_busy ? gs_xbits : (seq_busy ? seq_xbits : (fe_owns ? fe_xbits : obi_req_i.wdata[12:8]))),
      .accum_i  (gs_busy ? gs_accum : (seq_busy ? 1'b0 : (fe_owns ? fe_accum : obi_req_i.wdata[16]))),
      .xbank_i  (gs_busy ? gs_xbank : (seq_busy && seq_xbank)),
      .ready_o  (eng_ready),
      .done_o   (eng_done),
      .busy_o   (eng_busy),
      .res_o    (res)
  );

  // ------------------------------------------------------------------ HopCIM-AP power domains
  assign dom_en = SEQ_AP && ap_ctrl[1];
  assign d_req[D_FE]  = aud_fe_req || (fe_go && !aud_en);
  assign d_req[D_SEQ] = aud_seq_req || (seq_go && !aud_en);
  assign d_req[D_CIM] = d_req[D_FE] || d_req[D_SEQ];
  assign d_req[D_AD]  = seq_net_req || (seq_go && !aud_en && !obi_req_i.wdata[30]);   // network-only: at its start
  assign d_rel[D_FE]  = fe_done;
  assign d_rel[D_SEQ] = seq_done;
  assign d_rel[D_AD]  = seq_done;
  assign d_rel[D_CIM] = !fe_busy && !seq_busy && !d_req[D_FE] && !d_req[D_SEQ];
  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      d_on <= 4'd0;
      for (int d = 0; d < 4; d++) d_cnt[d] <= 6'd0;
    end else begin
      for (int d = 0; d < 4; d++) begin
        if (!dom_en) begin
          d_on[d]  <= 1'b0;
          d_cnt[d] <= 6'd0;
        end else if (!d_on[d]) begin
          if (d_req[d]) begin
            d_on[d]  <= 1'b1;
            d_cnt[d] <= 6'(AP_W - 1);
          end
        end else begin
          if (d_cnt[d] != 6'd0) d_cnt[d] <= d_cnt[d] - 6'd1;
          if (d_rel[d]) d_on[d] <= 1'b0;
        end
      end
    end
  end
  always_comb for (int d = 0; d < 4; d++) d_rdy[d] = d_on[d] && (d_cnt[d] == 6'd0) && !d_rel[d];
  assign pon         = dom_en ? d_on : 4'hF;
  assign rdy_fe_all  = !dom_en || (d_rdy[D_FE] && d_rdy[D_CIM]);
  assign rdy_seq_all = !dom_en || (d_rdy[D_SEQ] && d_rdy[D_CIM]);
  assign rdy_net     = !dom_en || d_rdy[D_AD];
  assign rdy_cpu_seq = rdy_seq_all && (obi_req_i.wdata[30] || rdy_net);
`ifdef PD_SIM                                          // simulation only: an off domain's registers are held in reset
  assign rst_fe_n  = rst_ni && pon[D_FE];
  assign rst_cim_n = rst_ni && pon[D_CIM];
  assign rst_seq_n = rst_ni && pon[D_SEQ];
  assign rst_dwu_n = rst_ni && pon[D_AD];
`else
  assign rst_fe_n  = rst_ni;
  assign rst_cim_n = rst_ni;
  assign rst_seq_n = rst_ni;
  assign rst_dwu_n = rst_ni;
`endif

  // ------------------------------------------------------------------ registers
  logic signed [47:0] res_lat [16];
  logic        done_sticky, fe_done_sticky, seq_done_sticky, gs_done_sticky, cpu_done;
  logic [3:0]  irq_en;
  logic [31:0] done_cnt, ctrl_q, cycles, seq_ctrl_q;

  assign cpu_done = eng_done && !fe_owns && !sq_busy;  // passes while cim_fe or a sequencer runs are theirs

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      lock           <= 4'd0;
      done_sticky    <= 1'b0;
      fe_done_sticky <= 1'b0;
      seq_done_sticky <= 1'b0;
      irq_en         <= 4'd0;
      aud_ctrl       <= 15'd0;
      aud_net_km1    <= 4'd0;
      done_cnt       <= 32'd0;
      ctrl_q         <= 32'd0;
      cycles         <= 32'd0;
      seq_ctrl_q     <= 32'd0;
      seq_zp         <= 32'd0;
      gs_dbg         <= 1'b0;
      nbank          <= 2'd0;
      gs_done_sticky <= 1'b0;
      ap_ctrl        <= 2'd0;
      for (int n = 0; n < 16; n++) res_lat[n] <= '0;
    end else begin
      cycles <= cycles + 32'd1;
      if (lock != 4'd0) lock <= lock - 4'd1;
      if (gnt && go) begin
        lock        <= 4'd10;
        ctrl_q      <= obi_req_i.wdata;
        done_sticky <= 1'b0;
      end
      if (gnt && wr && is_reg && (off[7:0] == 8'h04) && obi_req_i.wdata[1]) done_sticky <= 1'b0;
      if (gnt && wr && is_reg && (off[7:0] == 8'h08)) irq_en <= obi_req_i.wdata[3:0];
      if (gnt && wr && is_reg && (off[7:0] == 8'h34)) begin
        aud_ctrl    <= obi_req_i.wdata[14:0];
        aud_net_km1 <= obi_req_i.wdata[19:16];
      end
      if (cpu_done) begin                              // a completion wins over a same-cycle go; with
        done_sticky <= 1'b1;                           // back-to-back passes track passes via DONE_CNT
        done_cnt    <= done_cnt + 32'd1;
        for (int n = 0; n < 16; n++) res_lat[n] <= res[n];
      end
      if (gnt && fe_go) fe_done_sticky <= 1'b0;
      if (gnt && wr && is_reg && (off[7:0] == 8'h14) && obi_req_i.wdata[1]) fe_done_sticky <= 1'b0;
      if (fe_done) fe_done_sticky <= 1'b1;
      if (gnt && seq_go) begin
        seq_ctrl_q      <= obi_req_i.wdata;
        seq_done_sticky <= 1'b0;
      end
      if (gnt && wr && is_reg && (off[7:0] == 8'h24) && obi_req_i.wdata[1]) seq_done_sticky <= 1'b0;
      if (gnt && wr && is_reg && (off[7:0] == 8'h28)) seq_zp <= {8'd0, obi_req_i.wdata[23:0]};
      if (SEQ_NET2 && gnt && wr && is_nreg && (off[9:0] == 10'h208)) gs_dbg <= obi_req_i.wdata[0];
      if (SEQ_DENSE && gnt && wr && is_nreg && (off[9:0] == 10'h20C)) nbank <= obi_req_i.wdata[1:0];
      if (gnt && net_go) gs_done_sticky <= 1'b0;
      if (gnt && wr && is_nreg && (off[9:0] == 10'h204) && obi_req_i.wdata[1]) gs_done_sticky <= 1'b0;
      if (gs_done) gs_done_sticky <= 1'b1;
      if (seq_done) seq_done_sticky <= 1'b1;
      if (SEQ_AP && gnt && wr && is_reg && (off[7:0] == 8'hC0)) ap_ctrl <= obi_req_i.wdata[1:0];
    end
  end

  assign irq_o = (done_sticky && irq_en[0]) || (fe_done_sticky && irq_en[1]) || (seq_done_sticky && irq_en[2]) ||
                 (gs_done_sticky && irq_en[2]) || (aud_pend && irq_en[3]);

  // ------------------------------------------------------------------ read data / response
  logic [31:0] rdata_d, rdata_q;
  logic        rvalid_q;
  always_comb begin
    rdata_d = 32'd0;
    if (is_reg) begin
      unique casez (off[7:0])
        8'h00:      rdata_d = ctrl_q;
        8'h04:      rdata_d = {29'd0, irq_o, done_sticky, eng_ready};
        8'h08:      rdata_d = {28'd0, irq_en};
        8'h0C:      rdata_d = done_cnt;
        8'h14:      rdata_d = {30'd0, fe_done_sticky, fe_busy};
        8'h18:      rdata_d = cycles;
        8'h20:      rdata_d = seq_ctrl_q;
        8'h24:      rdata_d = {19'd0, seq_wp_all, seq_layer, seq_class, 1'b0, seq_err, seq_done_sticky, seq_busy};
        8'h28:      rdata_d = seq_zp;
        8'h2C:      rdata_d = {12'd0, seq_lmx};
        8'h30:      rdata_d = {{16{seq_wmax[15]}}, seq_wmax};
        8'h34:      rdata_d = {12'd0, aud_net_km1, 1'b0, aud_ctrl};
        8'h38:      rdata_d = {aud_ndec, 8'd0, aud_class, 1'b0, aud_ovr, aud_pend, aud_en};
        8'h3C:      rdata_d = aud_nhop;
        8'hC0:      rdata_d = {30'd0, ap_ctrl};
        8'hC4:      rdata_d = {16'd0, aud_nskip};
        8'hC8:      rdata_d = {16'd0, aud_nskip_d};
        8'hCC:      rdata_d = {16'd0, aud_ap_f};
        8'hD4:      rdata_d = {24'd0, dws_ue, dws_ce, eng_ue, eng_ce, dws_verr, dws_rdy, eng_verr, eng_w_rdy};
        8'hD8:      rdata_d = eng_ncnt[0];
        8'hDC:      rdata_d = eng_ncnt[1];
        8'hE0:      rdata_d = eng_ncnt[4];
        8'hE4:      rdata_d = dws_ncnt[0];
        8'hE8:      rdata_d = dws_ncnt[1];
        8'hEC:      rdata_d = dws_ncnt[4];
        8'hF0:      rdata_d = eng_ncnt[5];
        8'hF4:      rdata_d = eng_ncnt[6];
        8'hF8:      rdata_d = dws_ncnt[5];
        8'hFC:      rdata_d = dws_ncnt[6];
        8'b01??_??00: rdata_d = res_lat[off[5:2]][31:0];
        8'b10??_??00: rdata_d = {{16{res_lat[off[5:2]][47]}}, res_lat[off[5:2]][47:32]};
        default:    rdata_d = 32'd0;
      endcase
    end else if (is_nreg) begin
      if (off[9:0] == 10'h204) rdata_d = {24'd0, gs_class, 1'b0, gs_err, gs_done_sticky, gs_busy};
      else if (off[9:0] == 10'h208) rdata_d = {31'd0, gs_dbg};
      else if (SEQ_DENSE && (off[9:0] == 10'h20C)) rdata_d = {30'd0, nbank};
      else if (off[9:8] == 2'b11 && off[7:6] == 2'b00) rdata_d = {{24{gs_logit[7]}}, gs_logit};  // 0x7300 + 4 n: logits
    end else if (is_lraw) rdata_d = lraw_rdata;
    else if (is_logit) rdata_d = {{24{logit_rdata[7]}}, logit_rdata};
  end

  // ACT (BRAM) and FEAT (registered read) data come in the rvalid cycle
  logic act_rd_q, feat_rd_q, samp_rd_q;
  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      rvalid_q  <= 1'b0;
      rdata_q   <= 32'd0;
      act_rd_q  <= 1'b0;
      feat_rd_q <= 1'b0;
      samp_rd_q <= 1'b0;
    end else begin
      rvalid_q  <= gnt;
      rdata_q   <= rdata_d;
      act_rd_q  <= gnt && !obi_req_i.we && is_act;
      feat_rd_q <= gnt && !obi_req_i.we && is_feat;
      samp_rd_q <= gnt && !obi_req_i.we && is_samp;
    end
  end

  // maximum sample written since the window path last took it (signed; -32768 = none)
  logic samp_wr;
  assign samp_wr = gnt && wr && is_samp;
  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) blk_max <= 16'h8000;
    else if (seq_bmax_take) blk_max <= samp_wr ? obi_req_i.wdata[15:0] : 16'h8000;
    else if (samp_wr && ($signed(obi_req_i.wdata[15:0]) > $signed(blk_max))) blk_max <= obi_req_i.wdata[15:0];
  end

  assign obi_rsp_o.gnt    = gnt;
  assign obi_rsp_o.rvalid = rvalid_q;
  assign obi_rsp_o.rdata  = (act_rd_q && gs_dbg) ? gs_dbg_rdata : act_rd_q ? {{24{act_rdata[7]}}, act_rdata} :
                            feat_rd_q ? feat_rdata : samp_rd_q ? {{16{samp_q[15]}}, samp_q} : rdata_q;

endmodule

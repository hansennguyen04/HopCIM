// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
//
// cim_engine: FPGA emulation of a bit-serial digital CIM built from 64-row x 16-column int8
// macros (one macro, called a tile, is active per pass). See docs/ENGINE_SPEC.md.
//
// Timing contract (cycles are clock edges at which signals are sampled):
//   a pass accepted at edge t0 (start_i && ready_o) asserts done_o at edge t0 + D + 5,
//   D = max(8, b), b = effective input width (1..XB); the next pass may start at edge t0 + D.
// Results: res_o[n] = (accum ? previous : 0) + sum_r W[tile][r][n] * sext_b(x[r]), x being the
// input bank named at the start of the pass (two banks of 64 rows, so the next input vector can
// be written while a pass runs).
// The emulation computes 8 rows x 16 columns per cycle (128 multipliers) from BRAM-resident
// weights; results are bit-exact, the SoC-visible timing is that of the modelled CIM, and no
// CIM energy or area is emulated.
//
// Digital NOR-flash version 2 (branch hopcim-digital-nor-cim, docs/nor/NOR2_DESIGN.md): the weights live in NOR-flash
// PIM arrays (rtl/nor_flash.sv: the memory partner's behavioural model, clocked, with SECDED ECC per page), the only
// copy. A pass sends one burst read of the 8 pages of its tile ({tile, row group}) to the 4 arrays, and the pages
// stream into the multipliers. Changes to the contract: (1) the read latency L = ceil(NOR_READ_NS / clock period)
// (SENSE_CYC): the pass streams L - 1 cycles later, so done comes at t0 + D + L + 4 and the next start at
// t0 + D + L - 1 (L = 1 at the defaults, 200 ns at 4.096 MHz: the original contract); (2) ready_o is also low while the
// flash programs or erases (or holds a request); (3) a weight write is a program request (a read-modify-write of its
// page), taken only when w_rdy_o, run once no pass is in flight; a write overwrites, as the partner's model does.

module cim_engine #(
    parameter int unsigned TILES = 64,               // resident tiles (1 KiB of weights each)
    parameter int unsigned XB    = 24,               // maximum input width
    parameter int unsigned ACCW  = 48,               // accumulator width
`ifdef NOR_CLK_PS
    parameter int unsigned NOR_CLK_PS   = `NOR_CLK_PS,   // NOR: the clock period the flash times are counted in
`else
    parameter int unsigned NOR_CLK_PS   = 244141,        // 4.096 MHz, the always-on design point
`endif
`ifdef NOR_READ_NS
    parameter int unsigned NOR_READ_NS  = `NOR_READ_NS,  // NOR: read latency [D]
`else
    parameter int unsigned NOR_READ_NS  = 200,
`endif
    parameter int unsigned NOR_BURST_NS = 5,             // NOR: burst word interval [D]
`ifdef NOR_PROG_NS
    parameter int unsigned NOR_PROG_NS  = `NOR_PROG_NS,  // NOR: write latency [D]
`else
    parameter int unsigned NOR_PROG_NS  = 2000,
`endif
    parameter int unsigned NOR_ERASE_NS = 1000000,       // NOR: sector (tile) erase [A]
    parameter int unsigned NOR_LOOPS    = 4,             // NOR: program-verify loops before a verify error
`ifdef NOR_ECC
    parameter bit          NOR_ECC      = `NOR_ECC,      // NOR: SECDED on every page (0: the control)
`else
    parameter bit          NOR_ECC      = 1'b1,
`endif
    localparam int unsigned TW   = $clog2(TILES)
) (
    input  logic                   clk_i,
    input  logic                   rst_ni,
    // weight write: w_data_i[8k+7:8k] is the weight of column 4*w_word_i+k of row w_row_i
    input  logic                   w_we_i,
    input  logic [TW-1:0]          w_tile_i,
    input  logic [5:0]             w_row_i,
    input  logic [1:0]             w_word_i,
    input  logic [31:0]            w_data_i,
    output logic                   w_rdy_o,          // NOR: a program (w_we_i) or erase request is taken now
    // NOR: erase tile nor_er_tile_i, or the whole array (nor_er_all_i); taken when w_rdy_o and no w_we_i
    input  logic                   nor_er_i,
    input  logic                   nor_er_all_i,
    input  logic [TW-1:0]          nor_er_tile_i,
    input  logic                   nor_clr_i,         // NOR: clears nor_verr_o, nor_ce_o, nor_ue_o
    output logic                   nor_verr_o,        // NOR: a program failed its verify (sticky)
    output logic                   nor_ce_o,          // NOR: a sensed page had one wrong bit, corrected (sticky)
    output logic                   nor_ue_o,          // NOR: a sensed page had an uncorrectable error (sticky)
    output logic [31:0]            nor_cnt_o [7],     // NOR: page reads, program operations, verify reads, erases,
                                                      //      failed programs, corrected reads, uncorrectable reads
    // input vector register file (the pass's bank must stay stable for 9 edges after the pass is
    // accepted). Port 1 writes row x_idx_i of bank 0 (CPU, front-end). Port 2 writes up to 8
    // consecutive rows xw_row_i .. xw_row_i + 7 of bank xw_bank_i at once (layer sequencer):
    // xw_data_i[l] is the row in lane l (row % 8 == l), xw_mask_i[l] enables it. Port 2 has priority.
    input  logic                   x_we_i,
    input  logic [5:0]             x_idx_i,
    input  logic [XB-1:0]          x_data_i,
    input  logic                   xw_we_i,
    input  logic                   xw_bank_i,
    input  logic [5:0]             xw_row_i,
    input  logic [7:0]             xw_mask_i,
    input  logic [XB-1:0]          xw_data_i [8],
    // pass interface
    input  logic                   start_i,
    input  logic [TW-1:0]          tile_i,
    input  logic [4:0]             xbits_i,           // 0 is treated as 1, values > XB as XB
    input  logic                   accum_i,
    input  logic                   xbank_i,          // input bank the pass reads
    output logic                   ready_o,
    output logic                   done_o,
    output logic                   busy_o,           // a pass is in flight (done not yet given)
    output logic signed [ACCW-1:0] res_o [16]
);

  localparam int unsigned N     = 16;                // columns per tile
  localparam int unsigned LANES = 8;                 // rows per cycle
  localparam int unsigned AW    = TW + 3;            // lane address {tile, row group}
  localparam int unsigned PW    = XB + 8;            // product width
  localparam int unsigned SW    = PW + 3;            // width of a sum of 8 products

  typedef struct packed {
    logic       first;                               // first row group of a pass
    logic       last;                                // last row group of a pass
    logic       accum;
    logic       bank;                                // input bank
    logic [4:0] xb;                                  // effective input width
    logic [4:0] dm8;                                 // D - 8
    logic [2:0] grp;                                 // row group (rows 8*grp .. 8*grp+7)
  } meta_t;

  function automatic logic [4:0] eff_bits(input logic [4:0] b);
    if (b == 5'd0) return 5'd1;
    if (b > 5'(XB)) return 5'(XB);
    return b;
  endfunction

  function automatic logic [4:0] pass_d(input logic [4:0] b);
    return (b > 5'd8) ? b : 5'd8;
  endfunction

  // sign-extend the low b bits of v (what a b-plane bit-serial macro sees)
  function automatic logic signed [XB-1:0] sext_b(input logic [XB-1:0] v, input logic [4:0] b);
    logic [XB-1:0] r;
    for (int k = 0; k < int'(XB); k++) r[k] = (k < int'(b)) ? v[k] : v[b-5'd1];
    return r;
  endfunction

  // ------------------------------------------------------------------ issue control
  logic          issuing;
  logic [2:0]    grp;
  logic [TW-1:0] tile_q;
  logic [4:0]    xb_q, dm8_q, gap;
  logic          acc_q, xbank_q;
  logic [4:0]    b_in, d_in;
  logic          nor_rdy;                            // NOR: the flash is idle (nothing programs, erases or waits)
  logic          nreq;                               // NOR: the pass's burst read request (the cycle after its start)
  // NOR: read latency and burst interval in cycles, rounded up, at least 1 (as nor_pkg::cyc, which comes later in the
  // file lists)
  localparam longint unsigned RD_PS = 64'(NOR_READ_NS) * 1000, BU_PS = 64'(NOR_BURST_NS) * 1000, T_PS = 64'(NOR_CLK_PS);
  localparam int unsigned SENSE_CYC = (RD_PS <= T_PS) ? 1 : int'((RD_PS + T_PS - 1) / T_PS);
  localparam int unsigned IVL_CYC   = (BU_PS <= T_PS) ? 1 : int'((BU_PS + T_PS - 1) / T_PS);
  localparam int unsigned SCW = (SENSE_CYC > 1) ? $clog2(SENSE_CYC) : 1;
  if ((SENSE_CYC < 1) || (SENSE_CYC > 8)) begin : g_sense_cfg  // the 5-bit gap holds D - 1 + L - 1 <= 30
    $error("cim_engine: the flash read latency is 1..8 cycles");
  end
  if (IVL_CYC != 1) begin : g_burst_cfg              // the pipeline takes one row group per cycle
    $error("cim_engine: the flash burst interval must be one cycle");
  end
  logic [SCW-1:0] swait;                             // NOR: latency cycles left before the pass streams (L > 1)

  assign b_in    = eff_bits(xbits_i);
  assign d_in    = pass_d(b_in);
  assign ready_o = (gap == 5'd0) && nor_rdy;

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      issuing <= 1'b0;
      grp     <= 3'd0;
      tile_q  <= '0;
      xb_q    <= 5'd8;
      dm8_q   <= 5'd0;
      acc_q   <= 1'b0;
      xbank_q <= 1'b0;
      gap     <= 5'd0;
      swait   <= '0;
      nreq    <= 1'b0;
    end else begin
      nreq <= start_i && ready_o;
      if (gap != 5'd0) gap <= gap - 5'd1;
      if (issuing) begin
        grp <= grp + 3'd1;
        if (grp == 3'd7) issuing <= 1'b0;
      end
      if (swait != '0) begin                         // C > 1: the tile is being sensed
        swait <= swait - SCW'(1);
        if (swait == SCW'(1)) begin
          issuing <= 1'b1;
          grp     <= 3'd0;
        end
      end
      if (start_i && ready_o) begin                  // overrides the end of the previous pass
        if (SENSE_CYC <= 1) begin
          issuing <= 1'b1;
          grp     <= 3'd0;
        end else swait <= SCW'(SENSE_CYC - 1);
        tile_q  <= tile_i;
        xb_q    <= b_in;
        dm8_q   <= d_in - 5'd8;
        acc_q   <= accum_i;
        xbank_q <= xbank_i;
        gap     <= d_in - 5'd1 + 5'(SENSE_CYC - 1);
      end
    end
  end

  // ------------------------------------------------------------------ weights: NOR-flash PIM arrays (read per pass)
  // 4 arrays of 256-bit pages. Array a holds what the original's lanes 2a and 2a + 1 held: page {tile, g} of array a is
  // row 8g + 2a (column words 0..3, bits 0..127) and row 8g + 2a + 1 (bits 128..255) of the tile. A pass's burst read
  // of pages {tile, 0} .. {tile, 7} delivers row group g in its g-th cycle, which the stage-2 operand registers take
  // exactly as the original took its block-RAM words. A weight write (one 32-bit word) is a read-modify-write of its
  // page; a sector is one tile (8 pages).
  localparam int unsigned NARR = LANES / 2;
  logic [AW-1:0] waddr;
  logic [31:0]   wword [LANES][4];                   // page words (stage 1)
  logic [255:0]  nor_q [NARR];
  logic          nor_v;
  logic [AW-1:0] nor_pg;
  assign waddr = {w_tile_i, w_row_i[5:3]};
  for (genvar l = 0; l < int'(LANES); l++) begin : g_lane
    for (genvar q = 0; q < 4; q++) begin : g_word
      assign wword[l][q] = nor_q[l/2][32*((l%2)*4+q) +: 32];
    end
  end
  nor_flash #(.NSUB(NARR), .W(256), .DEPTH(TILES*8), .SECTOR(8), .CLK_PS(NOR_CLK_PS), .READ_NS(NOR_READ_NS),
              .BURST_NS(NOR_BURST_NS), .PROG_NS(NOR_PROG_NS), .ERASE_NS(NOR_ERASE_NS), .MAX_LOOPS(NOR_LOOPS),
              .BURST_MAX(16), .ECC(NOR_ECC), .ID(0)) i_nor (
      .clk_i,
      .rst_ni,
      .rd_en_i   (nreq),
      .rd_addr_i ({tile_q, 3'd0}),
      .rd_len_i  (5'd8),
      .rd_data_o (nor_q),
      .rd_valid_o(nor_v),
      .rd_page_o (nor_pg),
      .go_i      (!busy_o),                          // a program or erase starts once no pass is in flight
      .pg_req_i  (w_we_i),
      .pg_sub_i  (w_row_i[2:1]),
      .pg_word_i ({w_row_i[0], w_word_i}),
      .pg_addr_i (waddr),
      .pg_data_i (w_data_i),
      .er_req_i  (nor_er_i && !w_we_i),
      .er_all_i  (nor_er_all_i),
      .er_addr_i ({nor_er_tile_i, 3'd0}),
      .clr_i     (nor_clr_i),
      .rdy_o     (nor_rdy),
      /* verilator lint_off PINCONNECTEMPTY */
      .active_o  (),
      /* verilator lint_on PINCONNECTEMPTY */
      .verr_o    (nor_verr_o),
      .ce_o      (nor_ce_o),
      .ue_o      (nor_ue_o),
      .n_cnt_o   (nor_cnt_o)
  );
  assign w_rdy_o = nor_rdy;

  // ------------------------------------------------------------------ pipeline
  logic  v1, v2, v3, v4;
  // later stages carry the whole record; xb and grp are only consumed by stage 2
  /* verilator lint_off UNUSEDSIGNAL */
  meta_t m1, m2, m3, m4;
  /* verilator lint_on UNUSEDSIGNAL */
  logic signed [XB-1:0]  xop [LANES];                 // stage 2 operands
  logic [N*8-1:0]        wq  [LANES];
  (* use_dsp = "yes" *) logic signed [PW-1:0] prod [LANES][N];  // stage 3
  logic signed [SW-1:0]  s_lo [N], s_hi [N];         // stage 4 partial sums
  logic signed [ACCW-1:0] acc [N];
  logic signed [ACCW-1:0] acc_next [N];

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      v1 <= 1'b0; v2 <= 1'b0; v3 <= 1'b0; v4 <= 1'b0;
      m1 <= '0;   m2 <= '0;   m3 <= '0;   m4 <= '0;
    end else begin
      v1 <= issuing;
      m1 <= '{first: (grp == 3'd0), last: (grp == 3'd7), accum: acc_q, bank: xbank_q, xb: xb_q, dm8: dm8_q,
              grp: grp};
      v2 <= v1; m2 <= m1;
      v3 <= v2; m3 <= m2;
      v4 <= v3; m4 <= m3;
    end
  end

`ifdef VERILATOR
  // NOR (simulation): every row group the pipeline takes is the page {tile, group} the pass needs, on a valid read
  logic [TW-1:0] t1;
  always_ff @(posedge clk_i) begin
    if (issuing) t1 <= tile_q;
    if (v1 && !(nor_v && (nor_pg == {t1, m1.grp})))
      $error("cim_engine: stage 1 took page %0d (valid %0d), the pass needs {tile %0d, group %0d}", nor_pg, nor_v, t1,
             m1.grp);
  end
`else
  /* verilator lint_off UNUSEDSIGNAL */
  logic nor_unused;
  assign nor_unused = nor_v ^ (^nor_pg);
  /* verilator lint_on UNUSEDSIGNAL */
`endif

  // ------------------------------------------------------------------ input register file
  // Row r of bank k is entry {k, r[5:3]} of lane r[2:0]: one 16-entry LUT-RAM per lane, one write
  // and one read per cycle. A port-2 write of rows row0 .. row0 + 7 gives lane l the row
  // row0 + ((l - row0) mod 8), i.e. entry row0[5:3], or row0[5:3] + 1 for the lanes that wrap.
  logic [XB-1:0] xrd [LANES];                        // stage-2 read of lane l
  for (genvar l = 0; l < int'(LANES); l++) begin : g_xlane
    (* ram_style = "distributed" *) logic [XB-1:0] xm [16];
    logic          xwe;
    logic [3:0]    xwa;
    logic [XB-1:0] xwd;
    /* verilator lint_off UNUSEDSIGNAL */
    logic [5:0]    xwr;                              // port-2 row of this lane (its lane bits are l)
    /* verilator lint_on UNUSEDSIGNAL */
    assign xwr = xw_row_i + {3'd0, 3'(l) - xw_row_i[2:0]};
    always_comb begin
      if (xw_we_i) begin
        xwe = xw_mask_i[l];
        xwa = {xw_bank_i, xwr[5:3]};
        xwd = xw_data_i[l];
      end else begin
        xwe = x_we_i && (x_idx_i[2:0] == 3'(l));
        xwa = {1'b0, x_idx_i[5:3]};
        xwd = x_data_i;
      end
    end
    always_ff @(posedge clk_i) begin
      if (xwe) xm[xwa] <= xwd;
    end
`ifdef CIM_ZERO_INIT                                 // FPGA LUT-RAM starts at 0; lets a 4-state simulator
    initial for (int i = 0; i < 16; i++) xm[i] = '0;  // model that (rows never written times 0 weights)
`endif
    assign xrd[l] = xm[{m1.bank, m1.grp}];
  end

  // stage 2: operands (row 8*grp + l uses lane l)
  always_ff @(posedge clk_i) begin
    for (int l = 0; l < int'(LANES); l++) begin
      xop[l] <= sext_b(xrd[l], m1.xb);
      wq[l]  <= {wword[l][3], wword[l][2], wword[l][1], wword[l][0]};
    end
  end

  // stage 3: 128 products
  always_ff @(posedge clk_i) begin
    for (int l = 0; l < int'(LANES); l++)
      for (int n = 0; n < int'(N); n++)
        prod[l][n] <= PW'(xop[l]) * PW'($signed(wq[l][n*8 +: 8]));
  end

  // stage 4: partial adder trees (4 + 4 products per column)
  always_ff @(posedge clk_i) begin
    for (int n = 0; n < int'(N); n++) begin
      s_lo[n] <= SW'(prod[0][n]) + SW'(prod[1][n]) + SW'(prod[2][n]) + SW'(prod[3][n]);
      s_hi[n] <= SW'(prod[4][n]) + SW'(prod[5][n]) + SW'(prod[6][n]) + SW'(prod[7][n]);
    end
  end

  // stage 5: accumulate
  always_comb begin
    for (int n = 0; n < int'(N); n++)
      acc_next[n] = ((m4.first && !m4.accum) ? ACCW'(0) : acc[n]) + ACCW'(s_lo[n]) + ACCW'(s_hi[n]);
  end

  logic       pending;
  logic [4:0] wait_cnt;
  assign done_o = pending && (wait_cnt == 5'd0);
  assign busy_o = (swait != '0) || issuing || v1 || v2 || v3 || v4 || pending;

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      for (int n = 0; n < int'(N); n++) begin
        acc[n]   <= '0;
        res_o[n] <= '0;
      end
      pending  <= 1'b0;
      wait_cnt <= 5'd0;
    end else begin
      if (pending) begin
        if (wait_cnt == 5'd0) pending <= 1'b0;
        else wait_cnt <= wait_cnt - 5'd1;
      end
      if (v4) begin
        for (int n = 0; n < int'(N); n++) acc[n] <= acc_next[n];
        if (m4.last) begin
          for (int n = 0; n < int'(N); n++) res_o[n] <= acc_next[n];
          pending  <= 1'b1;
          wait_cnt <= m4.dm8;
        end
      end
    end
  end

endmodule

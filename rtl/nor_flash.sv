// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
//
// Digital NOR-flash HopCIM, version 2 (docs/nor/NOR2_GATES.md, docs/nor/NOR2_DESIGN.md). One file, so that no file
// list changes, with five parts:
//   nor_pkg          constant functions: cycles from nanoseconds, the Hamming code's positions and masks
//   nor_secded_enc   SECDED Hamming encoder: K data bits -> {overall parity, R check bits, K data bits}
//   nor_secded_dec   its decoder: one wrong bit is corrected, two are detected
//   nor_pim_array    the memory partner's behavioural PIM-array model (mem_array_model_burst of the deck), made clocked
//                    and synthesizable: a burst read after a latency, a write that replaces the word after a latency
//   nor_flash        NSUB arrays side by side (one page address reads all of them), the program-verify and erase
//                    controller, ECC, counters, and the simulation-only features (faults, power events, volatile mode)
// FPGA block RAM emulates the cells. Not modelled, and not verifiable in RTL: sense margins, threshold distributions,
// retention physics, read disturb, endurance, temperature, high-voltage generation, energy and area.

/* verilator lint_off DECLFILENAME */
package nor_pkg;
/* verilator lint_on DECLFILENAME */
  // cycles of a clock of period clk_ps for a time of ns nanoseconds, rounded up, at least 1
  function automatic int unsigned cyc(int unsigned ns, int unsigned clk_ps);
    longint unsigned c;
    c = (64'(ns) * 1000 + 64'(clk_ps) - 1) / 64'(clk_ps);
    return (c < 1) ? 1 : int'(c);
  endfunction
  // check bits of a Hamming code for k data bits: the least r with 2^r >= k + r + 1
  function automatic int unsigned r_of(int unsigned k);
    for (int unsigned r = 1; r < 16; r++)
      if ((1 << r) >= k + r + 1) return r;
    return 16;
  endfunction
  // position (counted from 1) of data bit i in the Hamming code word: the i-th position that is not a power of two
  function automatic int unsigned dpos(int unsigned i);
    int unsigned n;
    n = 0;
    for (int unsigned p = 3; p < 4096; p++)
      if ((p & (p - 1)) != 0) begin
        if (n == i) return p;
        n++;
      end
    return 0;
  endfunction
  // the data bits that check bit j covers: bit i set when the position of data bit i has bit j set
  /* verilator lint_off UNUSEDSIGNAL */
  function automatic logic [511:0] mask(int unsigned k, int unsigned j);
    logic [511:0] m;
    int unsigned  n;
    m = '0;
    n = 0;
    for (int unsigned p = 3; p < 4096; p++)
      if (((p & (p - 1)) != 0) && (n < k)) begin
        m[n] = p[j];
        n++;
      end
    return m;
  endfunction
  /* verilator lint_on UNUSEDSIGNAL */
endpackage

// ===================================================================================================== SECDED encoder
module nor_secded_enc #(
    parameter int unsigned K = 256,
    localparam int unsigned R = nor_pkg::r_of(K)
) (
    input  logic [K-1:0] d_i,
    output logic [K+R:0] cw_o                     // {overall parity, check bits, data}
);
  logic [R-1:0] c;
  for (genvar j = 0; j < int'(R); j++) begin : g_c
    localparam logic [511:0] M = nor_pkg::mask(K, j);
    assign c[j] = ^(d_i & M[K-1:0]);
  end
  assign cw_o = {^{c, d_i}, c, d_i};              // even parity over the whole word
endmodule

// ===================================================================================================== SECDED decoder
module nor_secded_dec #(
    parameter int unsigned K = 256,
    localparam int unsigned R = nor_pkg::r_of(K)
) (
    input  logic [K+R:0] cw_i,
    output logic [K-1:0] d_o,                     // corrected data (one wrong bit); the stored data when ue_o
    output logic         ce_o,                    // exactly one bit was wrong, and it is corrected
    output logic         ue_o                     // two bits wrong (or a syndrome outside the word): not corrected
);
  logic [K-1:0] d;
  logic [R-1:0] c, s;
  logic         odd, in_word;
  assign d = cw_i[K-1:0];
  assign c = cw_i[K +: R];
  for (genvar j = 0; j < int'(R); j++) begin : g_s
    localparam logic [511:0] M = nor_pkg::mask(K, j);
    assign s[j] = c[j] ^ (^(d & M[K-1:0]));
  end
  assign odd    = ^cw_i;                          // an odd number of wrong bits
  assign in_word = (32'(s) <= K + R);              // the syndrome names a position of the word (0: the parity bit)
  assign ce_o   = odd && in_word;
  assign ue_o   = (!odd && (s != '0)) || (odd && !in_word);
  for (genvar i = 0; i < int'(K); i++) begin : g_fix
    localparam int unsigned P = nor_pkg::dpos(i);
    assign d_o[i] = d[i] ^ (odd && (s == R'(P)));
  end
endmodule

// ===================================================================================================== PIM array
// The deck's mem_array_model_burst (ShareToNYCU.pptx, slide 4; the deck is kept out of git), clocked. Times are in
// cycles here; nor_flash converts the deck's nanoseconds.
//   read   a request in cycle k (rd_en_i) shows word j of the burst on rd_data_o in cycle k + LAT + j * IVL, with
//          rd_valid_o in its first cycle and rd_last_o with the last word; the word stays on rd_data_o until the next
//          one (the page buffer). The address counter increments itself. A new request may come in the cycle the
//          previous burst shows its last word.
//   write  a request (wr_en_i) replaces the whole word PRG cycles later: wr_commit_o in the cycle that ends with the
//          write, wr_done_o in the next, as the deck's model does; its "pgv-pgm loop until pass" is run by nor_flash.
//   clear  clr_i writes 0 at once (the erase fill). The memory starts at 0 (the deck's INIT_MEM).
module nor_pim_array #(
    parameter int unsigned ADDR_W    = 10,
    parameter int unsigned DATA_W    = 266,       // stored bits per word (data and ECC)
    parameter int unsigned DEPTH     = 1 << ADDR_W,
    parameter int unsigned BURST_MAX = 16,
    parameter int unsigned LAT       = 1,         // read latency (cycles)
    parameter int unsigned IVL       = 1,         // cycles per burst word
    parameter int unsigned PRG       = 9,         // program latency (cycles)
    parameter bit          INIT_MEM  = 1'b1,
    localparam int unsigned BLW = $clog2(BURST_MAX + 1)
) (
    input  logic              clk_i,
    input  logic              rst_ni,
    input  logic              rd_en_i,
    input  logic [ADDR_W-1:0] rd_addr_i,
    input  logic [BLW-1:0]    rd_len_i,           // 1 .. BURST_MAX (0 reads one word, more reads BURST_MAX)
    output logic [DATA_W-1:0] rd_data_o,
    output logic [ADDR_W-1:0] rd_addr_o,          // the address of the word on rd_data_o
    output logic              rd_valid_o,
    output logic              rd_last_o,
    output logic              rd_busy_o,
    output logic              rd_more_o,          // a burst word is still to come
    input  logic              wr_en_i,            // taken when !wr_busy_o
    input  logic [ADDR_W-1:0] wr_addr_i,
    input  logic [DATA_W-1:0] wr_data_i,
    output logic              wr_commit_o,
    output logic              wr_done_o,
    output logic              wr_busy_o,
    input  logic              clr_i,
    input  logic [ADDR_W-1:0] clr_addr_i
);
  localparam int unsigned LCW = (LAT > 2) ? $clog2(LAT - 1) : 1;
  localparam int unsigned ICW = (IVL > 1) ? $clog2(IVL) : 1;
  localparam int unsigned PCW = (PRG > 1) ? $clog2(PRG) : 1;
  if ((LAT < 1) || (IVL < 1) || (PRG < 1)) begin : g_cfg
    $error("nor_pim_array: LAT, IVL and PRG are at least 1");
  end

  logic              pend, act, wbusy;
  logic [ADDR_W-1:0] pbase, ra_q, wa_q;
  logic [BLW-1:0]    plen, left, len_in;
  logic [LCW-1:0]    lcnt;
  logic [ICW-1:0]    icnt;
  logic [PCW-1:0]    wcnt;
  logic [DATA_W-1:0] wd_q;
  logic              ld_req, ld_pend, ld_next;   // the address register loads: a request (LAT = 1), a pending one, the next word

  assign len_in      = (rd_len_i == '0) ? BLW'(1) : ((32'(rd_len_i) > BURST_MAX) ? BLW'(BURST_MAX) : rd_len_i);
  assign ld_req      = rd_en_i && (LAT == 1);
  assign ld_pend     = pend && (lcnt == '0);
  assign ld_next     = act && (icnt == '0) && (left != '0);
  assign rd_valid_o  = act && (icnt == ICW'(IVL - 1));
  assign rd_last_o   = rd_valid_o && (left == '0);
  assign rd_busy_o   = pend || act;
  assign rd_more_o   = pend || (act && (left != '0));
  assign rd_addr_o   = ra_q;
  assign wr_commit_o = wbusy && (wcnt == '0);
  assign wr_busy_o   = wbusy;

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      pend <= 1'b0; act <= 1'b0; pbase <= '0; plen <= '0; left <= '0; lcnt <= '0; icnt <= '0;
      wbusy <= 1'b0; wcnt <= '0; wr_done_o <= 1'b0;
    end else begin
      // burst progress
      if (act) begin
        if (icnt != '0) icnt <= icnt - ICW'(1);
        else if (left != '0) begin left <= left - BLW'(1); icnt <= ICW'(IVL - 1); end
        else act <= 1'b0;
      end
      // a pending request whose latency has passed loads its first word
      if (pend) begin
        if (lcnt == '0) begin act <= 1'b1; left <= plen - BLW'(1); icnt <= ICW'(IVL - 1); pend <= 1'b0; end
        else lcnt <= lcnt - LCW'(1);
      end
      // a new request: loaded at once (LAT = 1) or held for LAT - 1 cycles
      if (rd_en_i) begin
        if (LAT == 1) begin act <= 1'b1; left <= len_in - BLW'(1); icnt <= ICW'(IVL - 1); end
        else begin pend <= 1'b1; pbase <= rd_addr_i; plen <= len_in; lcnt <= LCW'((LAT > 1) ? LAT - 2 : 0); end
      end
      // write: PRG cycles from the request to the commit
      wr_done_o <= wr_commit_o;
      if (wr_commit_o) wbusy <= 1'b0;
      else if (wbusy) wcnt <= wcnt - PCW'(1);
      if (wr_en_i && !wbusy) begin wbusy <= 1'b1; wcnt <= PCW'(PRG - 1); end
    end
  end

  // the address and data registers have no reset (block RAM address register; formal: any start value)
  always_ff @(posedge clk_i) begin
    if (ld_req) ra_q <= rd_addr_i;
    else if (ld_pend) ra_q <= pbase;
    else if (ld_next) ra_q <= ra_q + ADDR_W'(1);
    if (wr_en_i && !wbusy) begin wa_q <= wr_addr_i; wd_q <= wr_data_i; end
  end

  (* ram_style = "block" *) logic [DATA_W-1:0] mem [DEPTH];
`ifndef NOR_FORMAL                                // formal: the cells start with any contents (weights resident)
  initial if (INIT_MEM) for (int i = 0; i < int'(DEPTH); i++) mem[i] = '0;
`endif
  // one write statement (commit or erase fill, never both in a cycle): see docs/nor/NOR_RESULTS.md, deviation 9
  always_ff @(posedge clk_i)
    if (wr_commit_o || clr_i) mem[clr_i ? clr_addr_i : wa_q] <= clr_i ? '0 : wd_q;
  assign rd_data_o = mem[ra_q];
endmodule

// ===================================================================================================== nor_flash
// NSUB arrays of DEPTH pages of W data bits (plus SECDED bits when ECC). A sense request reads the same page address
// in every array (a burst of rd_len_i pages). A program request writes one 32-bit word of one page of one array: the
// controller waits until go_i, reads the page (LAT cycles), merges the word, encodes it, programs the page (PRG
// cycles), and in the cycle after the write requests the read-back (LAT cycles), compared as it arrives: 2 LAT + PRG + 2
// cycles from the request. The read-back is never requested in the cycle the write lands (an FPGA block RAM may return
// the old word then). A page that reads back wrong is programmed again, up to MAX_LOOPS times, then verr_o is set
// (sticky until clr_i). An erase sets a sector (or the whole array) to 0, a valid code word: ERS cycles, then one cycle
// per page.
//
// Fault injection (simulation, instance ID n): +NOR<n>_FI=<mode> +NOR<n>_FA=<page> +NOR<n>_FS=<array>
// +NOR<n>_FB=<stored bit> [+NOR<n>_FB2=<second stored bit>] +NOR<n>_FV=<value>. Stored bit b < W is data bit b; W .. W+R-1
// are the check bits, W+R the parity bit. Modes: 1 stuck-at FV (every read, sense and controller); 2 flip on the next FV
// sense reads of page FA; 3 weak cell: bit FB needs FV program loops; 4 retention loss: the bit(s) flip at every power-on.
module nor_flash #(
    parameter int unsigned NSUB      = 4,
    parameter int unsigned W         = 256,
    parameter int unsigned DEPTH     = 1024,
    parameter int unsigned SECTOR    = 8,
    parameter int unsigned CLK_PS    = 244141,    // clock period: 4.096 MHz, HopCIM's design point
    parameter int unsigned READ_NS   = 200,       // [D] read latency
    parameter int unsigned BURST_NS  = 5,         // [D] burst word interval
    parameter int unsigned PROG_NS   = 2000,      // [D] write latency
    parameter int unsigned ERASE_NS  = 1000000,   // [A] sector erase (the deck has no erase)
    parameter int unsigned MAX_LOOPS = 4,         // program-verify loops before a verify error
    parameter int unsigned BURST_MAX = 16,        // [D]
    parameter bit          ECC       = 1'b1,
    parameter int unsigned ID        = 0,
    localparam int unsigned AW  = $clog2(DEPTH),
    localparam int unsigned SBW = (NSUB > 1) ? $clog2(NSUB) : 1,
    localparam int unsigned NW  = W / 32,
    localparam int unsigned WW  = (NW > 1) ? $clog2(NW) : 1,
    localparam int unsigned BLW = $clog2(BURST_MAX + 1)
) (
    input  logic           clk_i,
    input  logic           rst_ni,
    // sense port: a burst read of the same page address in every array
    input  logic           rd_en_i,
    input  logic [AW-1:0]  rd_addr_i,
    input  logic [BLW-1:0] rd_len_i,
    output logic [W-1:0]   rd_data_o [NSUB],      // the visible word, corrected
    output logic           rd_valid_o,            // a sensed word is on rd_data_o (every array)
    output logic [AW-1:0]  rd_page_o,             // its page address
    // program and erase
    input  logic           go_i,                  // the owner lets a buffered program or erase start
    input  logic           pg_req_i,              // taken when rdy_o
    input  logic [SBW-1:0] pg_sub_i,
    input  logic [WW-1:0]  pg_word_i,
    input  logic [AW-1:0]  pg_addr_i,
    input  logic [31:0]    pg_data_i,
    input  logic           er_req_i,              // taken when rdy_o (pg_req_i has priority)
    input  logic           er_all_i,
    input  logic [AW-1:0]  er_addr_i,
    input  logic           clr_i,                 // clears verr_o, ce_o, ue_o
    output logic           rdy_o,                 // nothing buffered or running
    output logic           active_o,              // a program or erase runs: the array cannot be sensed
    output logic           verr_o,
    output logic           ce_o,                  // a sensed word had one wrong bit, corrected (sticky)
    output logic           ue_o,                  // a sensed word had an uncorrectable error (sticky)
    output logic [31:0]    n_cnt_o [7]            // sense reads (words, all arrays), program operations, verify reads,
                                                  // erases, failed programs, corrected reads, uncorrectable reads
);
  localparam int unsigned R   = ECC ? nor_pkg::r_of(W) : 0;
  localparam int unsigned CW  = ECC ? W + R + 1 : W;          // stored bits per page
  localparam int unsigned LAT = nor_pkg::cyc(READ_NS, CLK_PS);
  localparam int unsigned IVL = nor_pkg::cyc(BURST_NS, CLK_PS);
  localparam int unsigned PRG = nor_pkg::cyc(PROG_NS, CLK_PS);
  localparam int unsigned ERS = nor_pkg::cyc(ERASE_NS, CLK_PS);
  localparam int unsigned ECW = $clog2(ERS + 1);
  localparam int unsigned LW  = $clog2(MAX_LOOPS + 2);
  if ((W % 32) != 0) begin : g_cfg
    $error("nor_flash: W is a multiple of 32");
  end

  typedef enum logic [2:0] {S_IDLE, S_WAIT, S_RD, S_PRG, S_VRD, S_EWAIT, S_EWR} state_t;
  state_t          st;
  logic            op_er;
  logic [SBW-1:0]  op_sub;
  logic [WW-1:0]   op_word;
  logic [AW-1:0]   op_addr, er_end;
  logic [31:0]     op_data;
  logic [ECW-1:0]  ecnt;
  logic [LW-1:0]   loops;
  logic [CW-1:0]   pb_cw, pb_raw;                 // the page to program, the page as it was read

  logic           a_rd   [NSUB];
  logic [AW-1:0]  a_ra;
  logic [BLW-1:0] a_len;
  logic [CW-1:0]  a_q    [NSUB];                  // stored word on the read port
  logic [CW-1:0]  a_qf   [NSUB];                  // the same with injected faults (simulation)
  logic [AW-1:0]  a_addr [NSUB];
  logic           a_v    [NSUB];
  logic           a_more [NSUB];
  logic           a_wr   [NSUB];
  logic           a_dn   [NSUB];                  // the write has landed (the cycle after a_cm)
  logic [W-1:0]   dec_d  [NSUB];
  logic           dec_ce [NSUB];
  logic           dec_ue [NSUB];
  logic [CW-1:0]  wr_cw;                          // what the controller programs (simulation: with a weak cell)
  logic [CW-1:0]  new_cw;                         // the merged, encoded page
  logic [W-1:0]   merged;
  logic           c_rd;                           // the controller reads page op_addr of array op_sub
  logic           sense;                          // the visible words are sensed (not the controller's reads)
  logic           vdone;                          // the read-back is on the read port
  logic           vbad;                           // ... and differs from the page programmed
  logic           reprog;                         // ... and a program loop is left: program again

  assign rdy_o    = (st == S_IDLE);
  assign active_o = (st != S_IDLE) && (st != S_WAIT);
  assign sense    = (st != S_RD) && (st != S_VRD);
  assign vdone    = (st == S_VRD) && a_v[op_sub];
  assign vbad     = vdone && (a_qf[op_sub] != pb_cw);
  assign reprog   = vbad && (32'(loops) < MAX_LOOPS);

  // the controller's reads: the page to merge into (when the owner allows), and the read-back once the write landed
  assign c_rd  = ((st == S_WAIT) && go_i && !op_er) || ((st == S_PRG) && a_dn[op_sub]);
  assign a_ra  = c_rd ? op_addr : rd_addr_i;
  assign a_len = c_rd ? BLW'(1) : rd_len_i;

  // ------------------------------------------------------------------ arrays
  for (genvar a = 0; a < int'(NSUB); a++) begin : g_arr
    assign a_rd[a] = rd_en_i || (c_rd && (op_sub == SBW'(a)));
    assign a_wr[a] = (((st == S_RD) && a_v[a]) || reprog) && (op_sub == SBW'(a));
    nor_pim_array #(.ADDR_W(AW), .DATA_W(CW), .DEPTH(DEPTH), .BURST_MAX(BURST_MAX), .LAT(LAT), .IVL(IVL), .PRG(PRG),
                    .INIT_MEM(1'b1)) i_arr (
        .clk_i,
        .rst_ni,
        .rd_en_i    (a_rd[a]),
        .rd_addr_i  (a_ra),
        .rd_len_i   (a_len),
        .rd_data_o  (a_q[a]),
        .rd_addr_o  (a_addr[a]),
        .rd_valid_o (a_v[a]),
        /* verilator lint_off PINCONNECTEMPTY */
        .rd_last_o  (),
        .rd_busy_o  (),
        .wr_busy_o  (),
        .wr_commit_o(),
        /* verilator lint_on PINCONNECTEMPTY */
        .rd_more_o  (a_more[a]),
        .wr_en_i    (a_wr[a]),
        .wr_addr_i  (op_addr),
        .wr_data_i  (wr_cw),
        .wr_done_o  (a_dn[a]),
        .clr_i      (st == S_EWR),
        .clr_addr_i (op_addr)
    );
    if (ECC) begin : g_ecc
      nor_secded_dec #(.K(W)) i_dec (.cw_i(a_qf[a]), .d_o(dec_d[a]), .ce_o(dec_ce[a]), .ue_o(dec_ue[a]));
    end else begin : g_raw
      assign dec_d[a]  = a_qf[a];
      assign dec_ce[a] = 1'b0;
      assign dec_ue[a] = 1'b0;
    end
    assign rd_data_o[a] = dec_d[a];
  end
  assign rd_valid_o = a_v[0] && sense;            // a sensed word (not one of the controller's reads)
  assign rd_page_o  = a_addr[0];

  // ------------------------------------------------------------------ merge and encode
  always_comb begin
    merged = dec_d[op_sub];
    merged[32*op_word +: 32] = op_data;
  end
  if (ECC) begin : g_enc
    nor_secded_enc #(.K(W)) i_enc (.d_i(merged), .cw_o(new_cw));
  end else begin : g_noenc
    assign new_cw = merged;
  end

  // ------------------------------------------------------------------ controller and counters
  logic [2:0] n_sv, n_cv, n_uv;                   // sensed words, corrected, uncorrectable in this cycle
  always_comb begin
    n_sv = '0;
    n_cv = '0;
    n_uv = '0;
    for (int a = 0; a < int'(NSUB); a++)
      if (a_v[a] && sense) begin
        n_sv = n_sv + 3'd1;
        if (dec_ce[a]) n_cv = n_cv + 3'd1;
        if (dec_ue[a]) n_uv = n_uv + 3'd1;
      end
  end

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      st <= S_IDLE; op_er <= 1'b0; op_sub <= '0; op_word <= '0; op_addr <= '0; er_end <= '0; op_data <= '0;
      ecnt <= '0; loops <= '0; pb_cw <= '0; pb_raw <= '0;
      verr_o <= 1'b0; ce_o <= 1'b0; ue_o <= 1'b0;
      for (int k = 0; k < 7; k++) n_cnt_o[k] <= '0;
    end else begin
      n_cnt_o[0] <= n_cnt_o[0] + 32'(n_sv);
      n_cnt_o[5] <= n_cnt_o[5] + 32'(n_cv);
      n_cnt_o[6] <= n_cnt_o[6] + 32'(n_uv);
      if (n_cv != '0) ce_o <= 1'b1;
      if (n_uv != '0) ue_o <= 1'b1;
      if (clr_i) begin verr_o <= 1'b0; ce_o <= 1'b0; ue_o <= 1'b0; end
      unique case (st)
        S_IDLE:
          if (pg_req_i) begin
            st <= S_WAIT; op_er <= 1'b0; op_sub <= pg_sub_i; op_word <= pg_word_i; op_addr <= pg_addr_i;
            op_data <= pg_data_i;
          end else if (er_req_i) begin
            st <= S_WAIT; op_er <= 1'b1;
            op_addr <= er_all_i ? '0 : AW'((er_addr_i / AW'(SECTOR)) * AW'(SECTOR));
            er_end  <= er_all_i ? AW'(DEPTH - 1) : AW'((er_addr_i / AW'(SECTOR)) * AW'(SECTOR) + AW'(SECTOR - 1));
          end
        S_WAIT:
          if (go_i) begin st <= op_er ? S_EWAIT : S_RD; ecnt <= ECW'(ERS - 1); loops <= '0; end
        S_RD:                                     // the page arrives: merge, encode, program (a_wr)
          if (a_v[op_sub]) begin
            st <= S_PRG; pb_cw <= new_cw; pb_raw <= a_qf[op_sub]; loops <= LW'(1);
            n_cnt_o[1] <= n_cnt_o[1] + 32'd1;
          end
        S_PRG: if (a_dn[op_sub]) st <= S_VRD;     // the write landed; the read-back request goes out now (c_rd)
        S_VRD:
          if (vdone) begin
            n_cnt_o[2] <= n_cnt_o[2] + 32'd1;
            if (!vbad) st <= S_IDLE;
            else if (reprog) begin st <= S_PRG; loops <= loops + LW'(1); n_cnt_o[1] <= n_cnt_o[1] + 32'd1; end
            else begin st <= S_IDLE; verr_o <= 1'b1; n_cnt_o[4] <= n_cnt_o[4] + 32'd1; end
          end
        S_EWAIT:
          if (ecnt == '0) st <= S_EWR;
          else ecnt <= ecnt - ECW'(1);
        S_EWR:
          if (op_addr == er_end) begin st <= S_IDLE; n_cnt_o[3] <= n_cnt_o[3] + 32'd1; end
          else op_addr <= op_addr + AW'(1);
        default: st <= S_IDLE;
      endcase
    end
  end

  // ------------------------------------------------------------------ simulation: faults, power events, checks
`ifdef VERILATOR
  /* verilator lint_off PROCASSINIT */
  int unsigned fi_mode = 0, fi_addr = 0, fi_sub = 0, fi_bit = 0, fi_val = 0;
  int          fi_bit2 = -1;
  int unsigned fi_left = 0;                       // mode 2: flipped reads still to come
  logic        fi_hold = 1'b0;                    // mode 2: the visible word of array fi_sub carries the flips
  logic        fi_now;
  int unsigned pwr_offs = 0, pwr_ons = 0;         // power events so far; a bench or tb/ap_pd_sim.svh counts them up
  task automatic power_off(); pwr_offs++; endtask
  task automatic power_on();  pwr_ons++;  endtask
  bit fail_ok = 1'b0;
  initial begin
    fail_ok = $test$plusargs("NOR_FAIL_OK");
    void'($value$plusargs($sformatf("NOR%0d_FI=%%d", ID), fi_mode));
    void'($value$plusargs($sformatf("NOR%0d_FA=%%d", ID), fi_addr));
    void'($value$plusargs($sformatf("NOR%0d_FS=%%d", ID), fi_sub));
    void'($value$plusargs($sformatf("NOR%0d_FB=%%d", ID), fi_bit));
    void'($value$plusargs($sformatf("NOR%0d_FB2=%%d", ID), fi_bit2));
    void'($value$plusargs($sformatf("NOR%0d_FV=%%d", ID), fi_val));
    if (fi_mode == 2) fi_left = fi_val;
    if (fi_mode != 0)
      $display("nor_flash %0d: fault mode %0d, page %0d, array %0d, bit %0d, second bit %0d, value %0d", ID, fi_mode,
               fi_addr, fi_sub, fi_bit, fi_bit2, fi_val);
  end
  // mode 2: a sensed word of page fi_addr on array fi_sub carries the flips while it is visible
  assign fi_now = (fi_mode == 2) && (a_v[fi_sub] ? (sense && (a_addr[fi_sub] == AW'(fi_addr)) && (fi_left != 0))
                                                 : fi_hold);
  // the sensed reads of the fault's page on array fi_sub while a read fault (mode 1 or 2) is set, and those whose stored
  // bits the fault changed: with ECC, one changed bit per read must give CE = fi_hits, two must give UE = fi_hits
  int unsigned fi_reads = 0, fi_hits = 0;
  longint unsigned busy_cyc = 0;                  // cycles with a program or erase buffered or running (rdy_o low)
  always_ff @(posedge clk_i) begin
    if (!rdy_o) busy_cyc <= busy_cyc + 1;          // (rdy_o is high in reset)
    if (((fi_mode == 1) || (fi_mode == 2)) && a_v[fi_sub] && sense && (a_addr[fi_sub] == AW'(fi_addr))) begin
      fi_reads <= fi_reads + 1;
      if (a_qf[fi_sub] != a_q[fi_sub]) fi_hits <= fi_hits + 1;
    end
    if (a_v[fi_sub]) begin
      fi_hold <= fi_now;
      if (fi_now) fi_left <= fi_left - 1;
    end
    if (rd_en_i && active_o) $error("nor_flash %0d: sense while a program or erase runs", ID);
    if (rd_en_i && a_more[0]) $error("nor_flash %0d: sense request while a burst is still delivering", ID);
    if (c_rd && (rd_en_i || a_more[op_sub])) $error("nor_flash %0d: the controller's read meets a sense read", ID);
    if (pg_req_i && !rdy_o) $error("nor_flash %0d: program request while busy (lost)", ID);
    if (er_req_i && !rdy_o && !pg_req_i) $error("nor_flash %0d: erase request while busy (lost)", ID);
    if (vbad && !reprog && !fail_ok)
      $error("nor_flash %0d: program of page %0d, array %0d failed its verify", ID, op_addr, op_sub);
  end
  always_comb
    for (int a = 0; a < int'(NSUB); a++) begin
      a_qf[a] = a_q[a];
      if ((a == int'(fi_sub)) && (fi_mode == 1) && (a_addr[a] == AW'(fi_addr))) begin
        a_qf[a][fi_bit] = fi_val[0];
        if (fi_bit2 >= 0) a_qf[a][fi_bit2] = fi_val[0];
      end
      if ((a == int'(fi_sub)) && fi_now) begin
        a_qf[a][fi_bit] = ~a_qf[a][fi_bit];
        if (fi_bit2 >= 0) a_qf[a][fi_bit2] = ~a_qf[a][fi_bit2];
      end
    end
  // mode 3: a weak cell keeps its old value through program loops 1 .. FV - 1
  always_comb begin
    wr_cw = (st == S_RD) ? new_cw : pb_cw;
    if ((fi_mode == 3) && (op_sub == SBW'(fi_sub)) && (op_addr == AW'(fi_addr)) &&
        ((st == S_RD) ? (fi_val > 1) : (int'(loops) + 1 < int'(fi_val))))
      wr_cw[fi_bit] = (st == S_RD) ? a_qf[op_sub][fi_bit] : pb_raw[fi_bit];
  end
  // power events, applied at the falling edge like tb/ap_pd_sim.svh: the cells keep their contents, unless the
  // negative control NOR_VOLATILE (cells scrambled at every off and on) or fault mode 4 (the bits flip at power-on)
  for (genvar a = 0; a < int'(NSUB); a++) begin : g_pwr
    int unsigned seen_off = 0, seen_on = 0;
    /* verilator lint_off BLKSEQ */
    always @(negedge clk_i) begin
      if ((pwr_offs != seen_off) || (pwr_ons != seen_on)) begin
`ifdef NOR_VOLATILE
        for (int i = 0; i < int'(DEPTH); i++)
          for (int b = 0; b < int'(CW); b += 32) g_arr[a].i_arr.mem[i][b +: 32] = $urandom;
`endif
        if ((pwr_ons != seen_on) && (fi_mode == 4) && (a == int'(fi_sub))) begin
          g_arr[a].i_arr.mem[AW'(fi_addr)][fi_bit] = ~g_arr[a].i_arr.mem[AW'(fi_addr)][fi_bit];
          if (fi_bit2 >= 0) g_arr[a].i_arr.mem[AW'(fi_addr)][fi_bit2] = ~g_arr[a].i_arr.mem[AW'(fi_addr)][fi_bit2];
        end
        seen_off = pwr_offs;
        seen_on  = pwr_ons;
      end
    end
    /* verilator lint_on BLKSEQ */
  end
  final begin
    $display("nor_flash %0d: %0d page reads, %0d program operations, %0d verify reads, %0d erases, %0d failed programs, %0d corrected, %0d uncorrectable; power off %0d, on %0d",
             ID, n_cnt_o[0], n_cnt_o[1], n_cnt_o[2], n_cnt_o[3], n_cnt_o[4], n_cnt_o[5], n_cnt_o[6], pwr_offs, pwr_ons);
    $display("nor_flash %0d: flags verify %0d, CE %0d, UE %0d; ECC %0d; L %0d, P %0d; busy %0d cycles; fault page reads %0d, changed by the fault %0d",
             ID, verr_o, ce_o, ue_o, ECC, LAT, PRG, busy_cyc, fi_reads, fi_hits);
  end
  /* verilator lint_on PROCASSINIT */
`else
  assign a_qf  = a_q;
  assign wr_cw = (st == S_RD) ? new_cw : pb_cw;
`endif

endmodule

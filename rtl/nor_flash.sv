// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
//
// nor_flash: behavioural model of a NOR-flash array read by sense amplifiers, for the digital NOR-flash CIM
// version of HopCIM (docs/nor/NOR_GATES.md, docs/nor/NOR_DESIGN.md). FPGA block RAM emulates the cells.
//
// Modelled (synthesizable unless marked):
//   cells     NSUB sub-arrays of DEPTH words x W bits, one bit per cell, erased = 1. A sense reads the same word
//             of every sub-array at once (NSUB x W bits: the sense amplifiers of the macro).
//   sense     rd_en_i registers the sense address; rd_data_o is the sensed word from the next cycle on and holds
//             until the next sense (the sense amplifiers' output latch). One sense per cycle.
//   program   one word of one sub-array. The request waits in a one-entry buffer until go_i (the owner: no read
//             in flight), then: one cycle to sense the word, PROG_CYC cycles of program pulse (cells AND data: a
//             pulse can only clear bits), one verify sense, and again up to MAX_PULSES pulses until the word reads
//             back equal to the data. A word that still differs (a 0 that should be 1: no erase; a weak cell)
//             sets verr_o (sticky until clr_i) and counts a failure. Busy: PROG_CYC + 3 cycles per pulse-verify.
//   erase     a sector (SECTOR consecutive words of every sub-array, from er_addr_i rounded down) or the whole
//             array, to all ones: ERASE_CYC cycles, then one cycle per word.
//   counters  senses (rd_en_i), program pulses, verify senses, erases, failed program operations.
//   sim only  (Verilator) fault injection by plusargs (below); power-off events (tasks power_off / power_on): the
//             cells keep their contents (the sense-address registers are not scrambled: every sense and every verify
//             loads its address before the data is used); with +define+NOR_VOLATILE, a negative control, the cells are
//             scrambled; a protocol check.
// Not modelled, and not verifiable in RTL: sense margins, threshold distributions, retention physics, read
// disturb, endurance, temperature, high-voltage generation, energy and area.
//
// Fault injection (simulation, instance ID n): +NOR<n>_FI=<mode> +NOR<n>_FA=<word> +NOR<n>_FS=<sub-array>
// +NOR<n>_FB=<bit> +NOR<n>_FV=<value>. Modes: 1 stuck-at FV (every read of the cell); 2 transient flip of the
// cell on the next FV senses of word FA (sense port only, not verify); 3 weak cell, needs FV pulses to program;
// 4 retention loss, the cell reads 1 (erased) after the next power_on.

module nor_flash #(
    parameter int unsigned NSUB       = 32,
    parameter int unsigned W          = 32,
    parameter int unsigned DEPTH      = 1024,
    parameter int unsigned SECTOR     = 8,
    parameter int unsigned PROG_CYC   = 41,
    parameter int unsigned MAX_PULSES = 4,
    parameter int unsigned ERASE_CYC  = 4096,
    parameter int unsigned ID         = 0,
    localparam int unsigned AW  = $clog2(DEPTH),
    localparam int unsigned SBW = (NSUB > 1) ? $clog2(NSUB) : 1
) (
    input  logic           clk_i,
    input  logic           rst_ni,
    // sense port
    input  logic           rd_en_i,
    input  logic [AW-1:0]  rd_addr_i,
    output logic [W-1:0]   rd_data_o [NSUB],
    // program and erase
    input  logic           go_i,                 // the owner lets a buffered program or erase start
    input  logic           pg_req_i,             // taken when rdy_o
    input  logic [SBW-1:0] pg_sub_i,
    input  logic [AW-1:0]  pg_addr_i,
    input  logic [W-1:0]   pg_data_i,
    input  logic           er_req_i,             // taken when rdy_o (pg_req_i has priority)
    input  logic           er_all_i,
    input  logic [AW-1:0]  er_addr_i,
    input  logic           clr_i,                // clears verr_o
    output logic           rdy_o,                // nothing buffered or running
    output logic           active_o,             // a program or erase runs: the array cannot be sensed
    output logic           verr_o,
    output logic [31:0]    n_sense_o,
    output logic [31:0]    n_pulse_o,
    output logic [31:0]    n_verify_o,
    output logic [31:0]    n_erase_o,
    output logic [31:0]    n_fail_o
);

  typedef enum logic [2:0] {S_IDLE, S_WAIT, S_RD, S_PULSE, S_VRD, S_VCHK, S_EWAIT, S_EWR} state_t;
  localparam int unsigned CW = $clog2(((PROG_CYC > ERASE_CYC) ? PROG_CYC : ERASE_CYC) + 2);
  localparam int unsigned PW = $clog2(MAX_PULSES + 1);

  state_t          st;
  logic            op_er;
  logic [SBW-1:0]  op_sub;
  logic [AW-1:0]   op_addr, er_end;
  logic [W-1:0]    op_data;
  logic [CW-1:0]   cnt;
  logic [PW-1:0]   npulse;
  logic [AW-1:0]   ra_q;                         // the sensed address (sense amplifiers' latch)
  logic [W-1:0]    q [NSUB];                     // cells at ra_q
  logic [W-1:0]    q_rd [NSUB];                  // what the sense port delivers (sim: with injected faults)
  logic [W-1:0]    q_op;                         // the programmed sub-array's word, as sensed
  logic            we_pg, we_er;
  logic [W-1:0]    wd_pg;

  assign rdy_o    = (st == S_IDLE);
  assign active_o = (st != S_IDLE) && (st != S_WAIT);

  // ------------------------------------------------------------------ simulation-only state (Verilator)
`ifdef VERILATOR
  /* verilator lint_off PROCASSINIT */
  int unsigned fi_mode = 0, fi_addr = 0, fi_sub = 0, fi_bit = 0, fi_val = 0;
  int unsigned fi_left = 0;                      // mode 2: flips still to come
  logic        fi_now = 1'b0;                    // mode 2: the current sensed word carries a flip
  int unsigned pwr_offs = 0, pwr_ons = 0;        // power events so far; a bench or tb/ap_pd_sim.svh counts them up
  task automatic power_off(); pwr_offs++; endtask
  task automatic power_on();  pwr_ons++;  endtask
`endif

  // ------------------------------------------------------------------ cells
  logic [W-1:0] fault_hold;                      // sim: bits of the programmed word that a weak cell keeps
  for (genvar s = 0; s < int'(NSUB); s++) begin : g_sub
    (* ram_style = "block" *) logic [W-1:0] mem [DEPTH];
`ifndef NOR_FORMAL                               // formal: the cells start with any contents (weights resident)
    initial for (int i = 0; i < int'(DEPTH); i++) mem[i] = '1;       // delivered erased
`endif
    // one write statement (program or erase; never both in a cycle): Vivado maps a memory written by two separate
    // statements to LUT-RAM even with one address, which does not fit the FPGA (docs/nor/NOR_RESULTS.md, N10)
    always_ff @(posedge clk_i)
      if ((we_pg && (op_sub == SBW'(s))) || we_er) mem[op_addr] <= we_er ? '1 : wd_pg;
    assign q[s] = mem[ra_q];
`ifdef VERILATOR
    // power events, applied at the falling edge like tb/ap_pd_sim.svh: the cells keep their contents, unless the
    // negative control NOR_VOLATILE (cells scrambled at every off and on) or fault mode 4 (one cell reads erased)
    int unsigned seen_off = 0, seen_on = 0;
    /* verilator lint_off BLKSEQ */
    always @(negedge clk_i) begin
      if ((pwr_offs != seen_off) || (pwr_ons != seen_on)) begin
`ifdef NOR_VOLATILE
        for (int i = 0; i < int'(DEPTH); i++) mem[i] = W'({$urandom, $urandom});
`endif
        if ((pwr_ons != seen_on) && (fi_mode == 4) && (s == int'(fi_sub))) mem[AW'(fi_addr)][fi_bit] = 1'b1;
        seen_off = pwr_offs;
        seen_on  = pwr_ons;
      end
    end
    /* verilator lint_on BLKSEQ */
`endif
  end

  // ------------------------------------------------------------------ sense address
  always_ff @(posedge clk_i) begin
    if (rd_en_i) ra_q <= rd_addr_i;
    else if ((st == S_WAIT && go_i && !op_er) || (st == S_VRD)) ra_q <= op_addr;
  end

  // ------------------------------------------------------------------ program and erase control
  assign q_op  = q_rd[op_sub];
  assign wd_pg = (q_op & op_data) | fault_hold;  // a pulse clears the bits that are 0 in the data
  assign we_pg = (st == S_PULSE) && (cnt == CW'(PROG_CYC - 1));
  assign we_er = (st == S_EWR);

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      st <= S_IDLE; op_er <= 1'b0; op_sub <= '0; op_addr <= '0; er_end <= '0; op_data <= '0;
      cnt <= '0; npulse <= '0; verr_o <= 1'b0;
      n_sense_o <= '0; n_pulse_o <= '0; n_verify_o <= '0; n_erase_o <= '0; n_fail_o <= '0;
    end else begin
      if (rd_en_i) n_sense_o <= n_sense_o + 32'd1;
      if (clr_i) verr_o <= 1'b0;
      unique case (st)
        S_IDLE:
          if (pg_req_i) begin
            st <= S_WAIT; op_er <= 1'b0; op_sub <= pg_sub_i; op_addr <= pg_addr_i; op_data <= pg_data_i;
          end else if (er_req_i) begin
            st <= S_WAIT; op_er <= 1'b1;
            op_addr <= er_all_i ? '0 : AW'((er_addr_i / AW'(SECTOR)) * AW'(SECTOR));
            er_end  <= er_all_i ? AW'(DEPTH - 1) : AW'((er_addr_i / AW'(SECTOR)) * AW'(SECTOR) + AW'(SECTOR - 1));
          end
        S_WAIT:
          if (go_i) begin
            st <= op_er ? S_EWAIT : S_RD; cnt <= '0; npulse <= '0;
          end
        S_RD: st <= S_PULSE;                     // the word is sensed (ra_q = op_addr)
        S_PULSE: begin
          if (cnt == CW'(PROG_CYC - 1)) begin
            st <= S_VRD; cnt <= '0; npulse <= npulse + PW'(1); n_pulse_o <= n_pulse_o + 32'd1;
          end else cnt <= cnt + CW'(1);
        end
        S_VRD: begin st <= S_VCHK; n_verify_o <= n_verify_o + 32'd1; end
        S_VCHK:
          if (q_op == op_data) st <= S_IDLE;
          else if (npulse < PW'(MAX_PULSES)) st <= S_PULSE;
          else begin st <= S_IDLE; verr_o <= 1'b1; n_fail_o <= n_fail_o + 32'd1; end
        S_EWAIT:
          if (cnt == CW'(ERASE_CYC - 1)) begin st <= S_EWR; cnt <= '0; end
          else cnt <= cnt + CW'(1);
        S_EWR:
          if (op_addr == er_end) begin st <= S_IDLE; n_erase_o <= n_erase_o + 32'd1; end
          else op_addr <= op_addr + AW'(1);
        default: st <= S_IDLE;
      endcase
    end
  end

  // ------------------------------------------------------------------ sense output, faults (simulation)
`ifdef VERILATOR
  initial begin
    void'($value$plusargs($sformatf("NOR%0d_FI=%%d", ID), fi_mode));
    void'($value$plusargs($sformatf("NOR%0d_FA=%%d", ID), fi_addr));
    void'($value$plusargs($sformatf("NOR%0d_FS=%%d", ID), fi_sub));
    void'($value$plusargs($sformatf("NOR%0d_FB=%%d", ID), fi_bit));
    void'($value$plusargs($sformatf("NOR%0d_FV=%%d", ID), fi_val));
    if (fi_mode == 2) fi_left = fi_val;
    if (fi_mode != 0)
      $display("nor_flash %0d: fault mode %0d, word %0d, sub-array %0d, bit %0d, value %0d", ID, fi_mode, fi_addr,
               fi_sub, fi_bit, fi_val);
  end
  always_ff @(posedge clk_i) begin
    if (rd_en_i) begin
      fi_now <= (fi_mode == 2) && (rd_addr_i == AW'(fi_addr)) && (fi_left != 0);
      if ((fi_mode == 2) && (rd_addr_i == AW'(fi_addr)) && (fi_left != 0)) fi_left <= fi_left - 1;
    end else if ((st == S_WAIT && go_i && !op_er) || (st == S_VRD)) fi_now <= 1'b0;
    if (rd_en_i && active_o)
      $error("nor_flash %0d: sense while a program or erase runs", ID);
    if (pg_req_i && !rdy_o) $error("nor_flash %0d: program request while busy (lost)", ID);
    if (er_req_i && !rdy_o && !pg_req_i) $error("nor_flash %0d: erase request while busy (lost)", ID);
    // a failed program stops any bench, unless the bench expects failures (+NOR_FAIL_OK: the flash unit bench)
    if ((st == S_VCHK) && (q_op != op_data) && (npulse >= PW'(MAX_PULSES)) && !fail_ok)
      $error("nor_flash %0d: program of word %0d, sub-array %0d failed its verify (%h, wanted %h)", ID, op_addr, op_sub,
             q_op, op_data);
  end
  bit fail_ok = 1'b0;
  initial fail_ok = $test$plusargs("NOR_FAIL_OK");
  final $display("nor_flash %0d: %0d senses, %0d program pulses, %0d verify senses, %0d erases, %0d failed programs; power off %0d, on %0d",
                 ID, n_sense_o, n_pulse_o, n_verify_o, n_erase_o, n_fail_o, pwr_offs, pwr_ons);
  always_comb begin
    for (int s = 0; s < int'(NSUB); s++) begin
      q_rd[s] = q[s];
      if ((fi_mode == 1) && (s == int'(fi_sub)) && (ra_q == AW'(fi_addr))) q_rd[s][fi_bit] = fi_val[0];
    end
    fault_hold = '0;
    if ((fi_mode == 3) && (op_sub == SBW'(fi_sub)) && (op_addr == AW'(fi_addr)) && !op_data[fi_bit] &&
        (int'(npulse) + 1 < int'(fi_val)))
      fault_hold[fi_bit] = q_op[fi_bit];           // pulses 1 .. FV - 1 do not clear the weak cell; pulse FV does
  end
  always_comb
    for (int s = 0; s < int'(NSUB); s++) begin
      rd_data_o[s] = q_rd[s];
      if (fi_now && (s == int'(fi_sub))) rd_data_o[s][fi_bit] = ~q_rd[s][fi_bit];
    end
  /* verilator lint_on PROCASSINIT */

`else
  assign q_rd = q;
  assign fault_hold = '0;
  assign rd_data_o = q_rd;
`endif

endmodule

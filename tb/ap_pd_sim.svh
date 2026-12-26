// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// HopCIM-AP power-off simulation and domain monitor (docs/HOPCIM_AP_GATES.md, PD_SIM), included at module scope by the
// benches that instantiate cim_endpoint as `dut` with a clock `clk`; active with +define+PD_SIM. Simulation only.
//
// 1. While a domain is off, cim_endpoint holds the registers with a reset of that domain in reset (rst_*_n). Here,
//    every storage element without a reset in the domain is overwritten with pseudo-random data whenever the domain
//    turns off and again whenever it turns on: memories and register arrays alike. Nothing writes an off domain (the
//    monitor below stops the run otherwise), so this is observationally the same as overwriting them every cycle: any
//    value read while the domain is off, or after it is back on and before it is written, is random.
//      PD_FE   cim_fe: bbuf, ribuf, magbuf, the mel buffer
//      PD_CIM  cim_engine: the X banks of the 8 lanes
//      PD_SEQ  cim_seq: the DCT results (y1, y2), the row's features, the gather's operand registers, the pass tags,
//              the latched accumulators, the pool sums, the requant products held by the sign gate, the FEAT/ACT read
//              registers
//      PD_ACT  cim_seq: the 7 ACT lanes; PD_DWU: the depthwise unit's accumulators and weight register
//    The lraw output buffer of cim_fe, the window path's block-maximum ring, the lraw ring, FEAT, the parameters, the
//    DW store, the logits and the CIM weights stay powered and are never touched.
//    NOR-flash branch: the CIM weights (PD_CIM) and the DW store (PD_DWU) are NOR-flash arrays in the switched domains;
//    each turn-off and turn-on is a power event of the array (rtl/nor_flash.sv), which keeps its cells (non-volatile);
//    with +define+NOR_VOLATILE (negative control) the cells are scrambled like the volatile memories above.
// 2. An independent monitor stops the run (PD_SIM ERROR, FAIL) if a unit is started on a domain that has been on for
//    fewer than W cycles, or runs on one on for W cycles or fewer (front-end: PD_FE and PD_CIM; sequencer: PD_SEQ and
//    PD_CIM; network: PD_ACT/PD_DWU), if the sequencer,
//    the depthwise unit or the engine touches an off domain, or if the CPU accesses an off domain (ACT reads, X and
//    weight writes, engine passes).
`ifdef PD_SIM
  localparam int unsigned PDS_W = 64;
  logic [3:0]  pds_q = 4'hF;
  longint unsigned pds_cyc = 0;
  int unsigned pds_age [4] = '{0, 0, 0, 0};
  longint unsigned pds_rand [4] = '{0, 0, 0, 0};
  initial void'($urandom(32'h4150_5344));             // fixed seed: reproducible runs

  function automatic logic [63:0] r64();
    return {$urandom, $urandom};
  endfunction

  task automatic pds_fe();
    for (int i = 0; i < 512; i++) dut.g_fe_cim.i_fe.bbuf[i] = 34'(r64());
    for (int i = 0; i < 128; i++) begin
      dut.g_fe_cim.i_fe.ribuf[i]  = 42'(r64());
      dut.g_fe_cim.i_fe.magbuf[i] = 21'(r64());
    end
    for (int i = 0; i < 64; i++) dut.g_fe_cim.i_fe.mel_ram[i] = 40'(r64());
`ifdef AP_MUT_G
    for (int i = 0; i < 64; i++) dut.g_fe_cim.i_fe.lraw_q[i] = 32'(r64());   // mutant (g): lraw output buffer in PD_FE
`endif
  endtask

  task automatic pds_cim();
    for (int i = 0; i < 16; i++) begin
      dut.i_engine.g_xlane[0].xm[i] = 24'(r64());
      dut.i_engine.g_xlane[1].xm[i] = 24'(r64());
      dut.i_engine.g_xlane[2].xm[i] = 24'(r64());
      dut.i_engine.g_xlane[3].xm[i] = 24'(r64());
      dut.i_engine.g_xlane[4].xm[i] = 24'(r64());
      dut.i_engine.g_xlane[5].xm[i] = 24'(r64());
      dut.i_engine.g_xlane[6].xm[i] = 24'(r64());
      dut.i_engine.g_xlane[7].xm[i] = 24'(r64());
    end
  endtask

  task automatic pds_seq();
    for (int i = 0; i < 16; i++) begin
      dut.i_seq.y1[i]  = 32'(r64());
      dut.i_seq.lat[i] = 24'(r64());
    end
    for (int i = 0; i < 4; i++) begin
      dut.i_seq.y2[i]     = 32'(r64());
      dut.i_seq.feat_q[i] = 8'(r64());
      dut.i_seq.tq[i]     = $bits(dut.i_seq.tq[i])'(r64());
    end
    for (int i = 0; i < 12; i++) dut.i_seq.fb[i] = 8'(r64());
    for (int i = 0; i < 8; i++) dut.i_seq.g2_x[i] = 9'(r64());
    for (int i = 0; i < 7; i++) dut.i_seq.act_q[i] = 8'(r64());
    for (int i = 0; i < 32; i++) begin
      dut.i_seq.g_pool2.pool_e[i] = 16'(r64());
      dut.i_seq.g_pool2.pool_o[i] = 16'(r64());
    end
    dut.i_seq.q2_m = $bits(dut.i_seq.q2_m)'(r64());
    dut.i_seq.r2_m = $bits(dut.i_seq.r2_m)'(r64());
  endtask

  task automatic pds_ad();
    for (int i = 0; i < 4096; i++) begin
      dut.i_seq.g_act[0].am[i] = 8'(r64());
      dut.i_seq.g_act[1].am[i] = 8'(r64());
      dut.i_seq.g_act[2].am[i] = 8'(r64());
      dut.i_seq.g_act[3].am[i] = 8'(r64());
      dut.i_seq.g_act[4].am[i] = 8'(r64());
      dut.i_seq.g_act[5].am[i] = 8'(r64());
      dut.i_seq.g_act[6].am[i] = 8'(r64());
    end
    for (int b = 0; b < 2; b++)
      for (int i = 0; i < 7; i++) dut.i_seq.g_dwu.acc[b][i] = 20'(r64());
    for (int k = 0; k < 9; k++) dut.i_seq.g_dwu.wreg[k] = 56'(r64());   // (the pass sums read the accumulators)
  endtask

  task automatic pds_nor(input int d);                // NOR: a power event of the flash arrays in domain d
    if (d == 1) begin
      if (dut.pon[1]) dut.i_engine.i_nor.pwr_ons++; else dut.i_engine.i_nor.pwr_offs++;
    end
    if (d == 3) begin
      if (dut.pon[3]) dut.i_seq.g_dwu.i_dws.pwr_ons++; else dut.i_seq.g_dwu.i_dws.pwr_offs++;
    end
  endtask

  task automatic pds_stop(input string what);
    $display("PD_SIM ERROR at cycle %0d: %s (domains on %b, ages FE %0d CIM %0d SEQ %0d ACT/DWU %0d)", pds_cyc, what,
             dut.pon, pds_age[0], pds_age[1], pds_age[2], pds_age[3]);
    $display("FAIL");
    $finish;
  endtask

  // at the falling edge: every register has settled after the rising edge, and no RTL process runs
  always @(negedge clk) begin
    for (int d = 0; d < 4; d++) begin
      if (dut.pon[d] != pds_q[d]) begin              // a domain turned off or on
        pds_rand[d]++;
        case (d)
          0: pds_fe();
          1: pds_cim();
          2: pds_seq();
          default: pds_ad();
        endcase
        pds_nor(d);
      end
      pds_age[d] = (dut.dom_en && dut.pon[d]) ? pds_age[d] + 1 : 0;
    end
    pds_q = dut.pon;
    pds_cyc++;
    if (dut.dom_en) begin
      // a start needs its domains on for at least W cycles (the controller starts it exactly then)
      if (((dut.gnt && dut.fe_go && !dut.aud_en) || dut.aud_fe_go) && (pds_age[0] < PDS_W || pds_age[1] < PDS_W))
        pds_stop("the front-end is started on a domain on for < W cycles");
      if (((dut.gnt && dut.seq_go && !dut.aud_en) || dut.aud_seq_go) && (pds_age[2] < PDS_W || pds_age[1] < PDS_W))
        pds_stop("the sequencer is started on a domain on for < W cycles");
      if (dut.i_seq.net_start && pds_age[3] < PDS_W) pds_stop("the network is started on PD_ACT/PD_DWU on for < W cycles");
      if (dut.fe_busy && (pds_age[0] <= PDS_W || pds_age[1] <= PDS_W)) pds_stop("the front-end runs on a domain on for <= W cycles");
      if (dut.seq_busy && (pds_age[2] <= PDS_W || pds_age[1] <= PDS_W)) pds_stop("the sequencer runs on a domain on for <= W cycles");
      if (dut.i_seq.net_on && pds_age[3] <= PDS_W) pds_stop("the network runs on PD_ACT/PD_DWU on for <= W cycles");
      if (!dut.pon[3] && (dut.i_seq.act_we || dut.i_seq.act_we1 ||
                          (dut.i_seq.g_req && (dut.i_seq.lay != 4'd0) && (dut.i_seq.lay != 4'd9))))
        pds_stop("an ACT access while PD_ACT is off");
      if (!dut.pon[3] && (dut.i_seq.g_dwu.pl_on || (dut.i_seq.issue && dut.i_seq.du))) pds_stop("the depthwise unit runs while PD_DWU is off");
      if (!dut.pon[1] && (dut.eng_busy || dut.i_seq.xw_we_o)) pds_stop("the engine runs while PD_CIM is off");
      if (!dut.pon[2] && dut.seq_busy) pds_stop("the sequencer runs while PD_SEQ is off");
      if (dut.gnt && dut.obi_req_i.req) begin
        if (!dut.obi_req_i.we && dut.is_act && !dut.pon[3]) pds_stop("a CPU ACT read while PD_ACT is off");
        if (dut.obi_req_i.we && (dut.is_x || dut.is_w) && !dut.pon[1]) pds_stop("a CPU X or weight write while PD_CIM is off");
        if (dut.go && !dut.pon[1]) pds_stop("a CPU engine pass while PD_CIM is off");
      end
    end
  end
  final $display("PD_SIM: domains turned off or on (each time randomised): FE %0d, CIM %0d, SEQ %0d, ACT/DWU %0d",
                 pds_rand[0], pds_rand[1], pds_rand[2], pds_rand[3]);
`endif

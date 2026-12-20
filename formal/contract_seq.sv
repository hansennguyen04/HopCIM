// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// The timing contract of the keyword-spotting sequencer rtl/cim_seq.sv in its default build (S with the digital depthwise unit), for docs/FORMAL_SEQ_PLAN.md.
// It sees the run's settings and one answer about the audio (chg_i: the loudest sample of the window changed), nothing else. Cycles of a layer are counted from its start cycle 0,
// the cycle of start_i or the last cycle of the part before it.
//   T1  The words of the layer's first vector arrive in cycles 3 to 2 + w, one per cycle. The last of them starts the first pass.
//   T2  Passes follow every 9 cycles.
//   T3  The words of the next vector arrive one per cycle, from the cycle after the first pass of the vector before it. Banks alternate.
//   T4  The layer ends 20 + ceil(r / 2) cycles after its last pass starts on the engine, 7 + ceil(r / 2) on the unit. The next layer starts in that cycle.
//   T5  The window path: 69 cycles, 41 more for a new frame; then 94 for every feature row (40 words from cycle 4, passes in cycles 44 and 58); then 1.
//   T6  busy_o rises the cycle after start_i and falls the cycle after the last part ends, with done_o for one cycle.
// Engine layers (first convolution, pointwise): 125 vectors of w = 10 words and 4 passes, r = 16. Depthwise on the unit: 10 groups of 125 vectors of w = 9 words and 1 pass, r = 1 in
// the last one. Final layer: 1 vector, w = 64, 1 pass, r = 12.
package contract_seq_pkg;
  typedef enum logic [2:0] {IDLE, HEAD, ROW, LAST, NET} part_e;       // idle; window path: up to the loudness, a feature row, its last cycle; the network
  typedef enum logic [1:0] {HD, BODY, TAIL} stage_e;                  // before the layer's first pass; from it on; after its last pass
  typedef struct packed {
    part_e      part;
    logic       done, only, frame;                                    // done_o; settings of the run
    logic [3:0] stop;
    logic [6:0] n;                                                    // HEAD: cycles left; ROW: cycle of the row
    logic [5:0] rows;                                                 // rows left
    logic [3:0] lay;
    stage_e     st;
    logic [6:0] c;                                                    // HD: cycle of the layer; BODY: cycles since the first pass of vector (g, p); TAIL: since the last pass
    logic [3:0] g;
    logic [6:0] p;
    logic       b;                                                    // its bank
  } state_t;
  typedef struct packed {logic v, last, bank; logic [5:0] k; logic [3:0] g; logic [6:0] p;} word_t;     // a word arrives; the vector's last; its number; its vector

  function automatic logic unit(input state_t s); return (s.part == NET) && s.lay[0] && (s.lay != 4'd9); endfunction
  function automatic logic final_l(input state_t s); return s.lay == 4'd9; endfunction
  function automatic logic lastv(input state_t s); return final_l(s) || ((s.p == 7'd124) && (!unit(s) || (s.g == 4'd9))); endfunction
  function automatic logic [6:0] words(input state_t s); return unit(s) ? 7'd9 : final_l(s) ? 7'd64 : 7'd10; endfunction
  function automatic logic go(input state_t s);
    if (s.part == ROW) return (s.n == 7'd44) || (s.n == 7'd58);
    return (s.part == NET) && (s.st == BODY) && ((s.c == 7'd0) || (!unit(s) && ((s.c == 7'd9) || (s.c == 7'd18) || (s.c == 7'd27))));
  endfunction
  function automatic logic last_go(input state_t s);                  // the layer's last pass
    return (s.part == NET) && (s.st == BODY) && lastv(s) && (s.c == ((unit(s) || final_l(s)) ? 7'd0 : 7'd27));
  endfunction
  function automatic logic lay_end(input state_t s);
    return (s.part == NET) && (s.st == TAIL) && (s.c == (unit(s) ? 7'd8 : final_l(s) ? 7'd26 : 7'd28));
  endfunction
  function automatic logic fin(input state_t s); return (s.lay == 4'd9) || ((s.stop != 4'd0) && (s.lay == s.stop - 4'd1)); endfunction
  function automatic state_t nextv(input state_t s);                  // the next vector
    state_t n;
    n = s; n.done = 1'b0; n.b = !s.b;
    if (s.p != 7'd124) n.p = s.p + 7'd1; else begin n.p = 7'd0; n.g = s.g + 4'd1; end
    return n;
  endfunction
  function automatic word_t word(input state_t s);
    word_t w; state_t v;
    w = '0;
    if (s.part == ROW) begin w.v = (s.n >= 7'd4) && (s.n <= 7'd43); w.k = 6'(s.n - 7'd4); w.last = (s.n == 7'd43); end
    else if ((s.part == NET) && (s.st == HD)) begin w.v = (s.c >= 7'd3); w.k = 6'(s.c - 7'd3); end
    else if ((s.part == NET) && (s.st == BODY)) begin
      v = nextv(s);
      if (s.c == 7'd0) begin w.v = unit(s) || final_l(s) || (s.p == 7'd0); w.last = 1'b1; w.bank = s.b; w.k = 6'(words(s) - 7'd1); w.g = s.g; w.p = s.p; end
      else begin w.v = !lastv(s) && (s.c <= (unit(s) ? 7'd8 : 7'd10)); w.last = !unit(s) && (s.c == 7'd10); w.bank = v.b; w.k = 6'(s.c - 7'd1); w.g = v.g; w.p = v.p; end
    end
    return w;
  endfunction
  function automatic logic [5:0] row(input state_t s, input logic [5:0] k);       // word k fills a bank from this row on
    return ((s.part == ROW) || final_l(s)) ? k : (s.lay == 4'd0) ? k << 2 : (k << 3) - k;
  endfunction
  function automatic logic [8:0] store(input state_t s, input logic [3:0] g, input logic [3:0] k);     // where the weights of tap k of group g are kept: 9 words a group, 90 a layer
    return 9'(90 * int'((s.lay - 4'd1) >> 1) + 9 * int'(g) + int'(k));
  endfunction
  function automatic state_t layer(input state_t s, input logic [3:0] lay);      // the state in cycle 1 of a layer
    state_t n;
    n = s; n.done = 1'b0; n.part = NET; n.lay = lay; n.st = HD; n.c = 7'd1; n.g = '0; n.p = '0; n.b = 1'b0; n.n = '0; n.rows = '0;
    return n;
  endfunction
  function automatic state_t step(input state_t s, input logic chg);  // one cycle of a run
    state_t n; logic over, next_l; logic [3:0] l;                     // the run is over; a layer starts, number l
    n = s; n.done = 1'b0; over = 1'b0; next_l = 1'b0; l = 4'd0;
    case (s.part)
      HEAD:
        if (s.n != 7'd1) n.n = s.n - 7'd1;
        else begin n.n = '0; n.rows = chg ? 6'd49 : {5'd0, s.frame}; n.part = (chg || s.frame) ? ROW : LAST; end
      ROW:
        if (s.n != 7'd93) n.n = s.n + 7'd1;
        else begin n.n = '0; n.rows = s.rows - 6'd1; if (s.rows == 6'd1) n.part = LAST; end
      LAST: begin over = s.only; next_l = !s.only; end
      NET:
        if (lay_end(s)) begin over = fin(s); next_l = !fin(s); l = s.lay + 4'd1; end
        else if ((s.st == HD) && (s.c == words(s) + 7'd1)) begin n.st = BODY; n.c = '0; end
        else if (last_go(s)) begin n.st = TAIL; n.c = 7'd1; end
        else if ((s.st == BODY) && (s.c == (unit(s) ? 7'd8 : 7'd35))) begin n = nextv(s); n.c = '0; end
        else n.c = s.c + 7'd1;
      default: over = 1'b1;
    endcase
    if (next_l) n = layer(s, l);
    if (over) n = '0;
    n.done = over && (s.part != IDLE);
    return n;
  endfunction
endpackage

module contract_seq import contract_seq_pkg::*; (
    input  logic       clk_i, rst_ni, start_i, wp_i, wp_only_i, wp_frame_i,
    input  logic [3:0] stop_i,
    input  logic       chg_i,                                         // read once per window path, in the last cycle of the loudness step
    output state_t     s_o,
    output word_t      w_o,
    output logic       go_o, gbank_o, unit_o, busy_o, done_o);
  state_t s, f, n;
  always_comb begin                                                   // the state after start_i
    f = '0; f.stop = stop_i; f.only = wp_only_i; f.frame = wp_frame_i;
    if (wp_i) begin f.part = HEAD; f.n = wp_frame_i ? 7'd110 : 7'd69; end else f = layer(f, 4'd0);
  end
  assign n = (s.part != IDLE) ? step(s, chg_i) : start_i ? f : '0;    // kept out of the clocked block: Verilator 5.040 orders inlined functions wrongly there (its "reorder" step)
  always_ff @(posedge clk_i or negedge rst_ni) if (!rst_ni) s <= '0; else s <= n;
  assign s_o     = s;
  assign w_o     = word(s);
  assign go_o    = go(s);
  assign gbank_o = (s.part == NET) && s.b;
  assign unit_o  = unit(s);
  assign busy_o  = (s.part != IDLE);
  assign done_o  = s.done;
endmodule

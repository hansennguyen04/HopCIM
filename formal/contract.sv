// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// The timing contract of docs/SEQ_SPEC.md section 6 as a machine (docs/FORMAL_PLAN.md). It sees the start, the number of records and the records, never the
// sequencer. Cycle by cycle: we_o an engine input write, go_o a pass start, busy_o and done_o as at the sequencer's ports.
module contract (
    input  logic        clk_i, rst_ni, start_i,
    input  logic [3:0]  nops_i,
    output logic [3:0]  lay_o,                        // the record the contract needs now
    input  logic [31:0] w0_i, w6_i, w7_i,             // its words 0, 6 and 7
    output logic        legal_o,                      // the record is legal (assumptions E3 to E5)
    output logic        we_o, wbank_o, go_o, gbank_o, busy_o, done_o);

  // ---- the five numbers, and the reuse of a bank (T3)
  localparam int FIRST = 14, NEXT = 37, WRITE_TO_GO = 1, ENGINE = 9, BUSY_LOW = 32, REUSE = 3;

  // ---- what the record says (SEQ_SPEC.md section 4)
  logic        dense, general;
  logic [6:0]  R, C, ow, oh, taps, nt, wpp, rtaps, words;  // nt: taps per row tile; wpp: words per tap; words: of the row tile being written
  logic [2:0]  mode;
  assign dense   = w6_i[0];
  assign general = w6_i[25];
  assign R    = {1'b0, w6_i[24:23], w0_i[22:19]};
  assign C    = {1'b0, w6_i[6:1]};
  assign ow   = dense ? 7'd1 : 7'(w7_i[5:0]) + 7'd1;
  assign oh   = dense ? 7'd1 : 7'(w7_i[11:6]) + 7'd1;
  assign taps = 7'(w7_i[17:12]) + 7'd1;
  assign mode = w7_i[24:22];
  always_comb case (mode)
    3'd0:    begin nt = 7'd64; wpp = 7'd1; end
    3'd1:    begin nt = 7'd8;  wpp = 7'd1; end
    3'd2:    begin nt = 7'd4;  wpp = 7'd2; end
    3'd3:    begin nt = 7'd2;  wpp = 7'd4; end
    default: begin nt = 7'd1;  wpp = 7'd8; end
  endcase
  logic [5:0]  w_oy, w_ox, w_c, w_r, w_k;             // the next write: word w_k of row tile w_r, column tile w_c, position w_oy, w_ox
  logic [12:0] earlier;                               // taps in the row tiles before this one
  assign earlier = 13'(w_r) * 13'(nt);
  assign rtaps  = (13'(taps) - earlier > 13'(nt)) ? nt : 7'(13'(taps) - earlier);
  assign words  = dense ? 7'd1 << w0_i[5:4] : 7'(rtaps * wpp);
  assign legal_o = (w0_i[3:0] == 4'd0) && (dense != general) && (R != 7'd0) && (dense ? (C != 7'd0) :
                   ((C == 7'd1) || (C == 7'd2) || (C == 7'd4)) && (mode <= 3'd4) && (20'(ow) * 20'(oh) * 20'(C) <= 20'd1024) &&
                   (13'(R) * 13'(nt) >= 13'(taps)) && ((13'(R) - 13'd1) * 13'(nt) < 13'(taps)));

  // ---- state
  logic [3:0]  nops;
  logic [5:0]  lead, low;                             // cycles until the layer's first write; until busy_o falls (0: no end in sight)
  logic        w_on;                                  // the layer has writes left
  logic        w_bank, i_bank;                        // bank of the vector being written; of the next pass
  logic [1:0]  used, full;                            // the bank holds (part of) a vector whose pass has not started; all of it
  logic [1:0]  cool [2];                              // cycles until a bank whose pass has started may be written
  logic [3:0]  gap;                                   // cycles until the engine is ready
  logic        v_end, l_end, last_go;                 // this write ends a vector; the layer's writes; this pass is the layer's last

  assign we_o    = busy_o && w_on && (lead == 6'd0) && ((w_k != 6'd0) || (!used[w_bank] && (cool[w_bank] == 2'd0)));   // T1, T2, T3, T5
  assign wbank_o = w_bank;
  assign go_o    = full[i_bank] && (gap == 4'd0);                                                                       // T4
  assign gbank_o = i_bank;
  assign v_end   = (7'(w_k) + 7'd1 == words);
  assign l_end   = v_end && (7'(w_r) + 7'd1 == R) && (7'(w_c) + 7'd1 == C) && (7'(w_ox) + 7'd1 == ow) && (7'(w_oy) + 7'd1 == oh);
  assign last_go = go_o && !w_on && !full[~i_bank];

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      busy_o <= 1'b0; done_o <= 1'b0; lay_o <= '0; nops <= '0; lead <= '0; low <= '0; w_on <= 1'b0; {w_oy, w_ox, w_c, w_r, w_k} <= '0;
      w_bank <= 1'b0; i_bank <= 1'b0; used <= '0; full <= '0; cool[0] <= '0; cool[1] <= '0; gap <= '0;
    end else begin
      done_o <= 1'b0;
      if (lead != 6'd0) lead <= lead - 6'd1;
      if (gap  != 4'd0) gap  <= gap - 4'd1;
      for (int b = 0; b < 2; b++) if (cool[b] != 2'd0) cool[b] <= cool[b] - 2'd1;
      if (we_o) begin
        used[w_bank] <= 1'b1;
        w_k <= w_k + 6'd1;
        if (v_end) begin                              // order of work: row tiles, column tiles, output columns, output rows
          full[w_bank] <= 1'b1; w_bank <= ~w_bank; w_k <= '0; w_r <= w_r + 6'd1;
          if (7'(w_r) + 7'd1 == R) begin
            w_r <= '0; w_c <= w_c + 6'd1;
            if (7'(w_c) + 7'd1 == C) begin
              w_c <= '0; w_ox <= w_ox + 6'd1;
              if (7'(w_ox) + 7'd1 == ow) begin w_ox <= '0; w_oy <= w_oy + 6'd1; end
            end
          end
          if (l_end) w_on <= 1'b0;
        end
      end
      if (go_o) begin
        full[i_bank] <= 1'b0; used[i_bank] <= 1'b0; cool[i_bank] <= 2'(REUSE - 1); gap <= 4'(ENGINE - 1); i_bank <= ~i_bank;
        if (last_go) begin
          if (lay_o + 4'd1 == nops) low <= 6'(BUSY_LOW - 1);
          else begin lay_o <= lay_o + 4'd1; lead <= 6'(NEXT - 1); w_on <= 1'b1; {w_oy, w_ox, w_c, w_r, w_k} <= '0; w_bank <= 1'b0; i_bank <= 1'b0; end
        end
      end
      if (low != 6'd0) begin
        low <= low - 6'd1;
        if (low == 6'd1) begin busy_o <= 1'b0; done_o <= 1'b1; end
      end
      if (start_i && !busy_o) begin
        busy_o <= 1'b1; nops <= nops_i; lay_o <= '0; lead <= 6'(FIRST - 1); w_on <= 1'b1; {w_oy, w_ox, w_c, w_r, w_k} <= '0; w_bank <= 1'b0; i_bank <= 1'b0;
      end
    end
  end
endmodule

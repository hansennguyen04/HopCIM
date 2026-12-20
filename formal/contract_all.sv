// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// The timing contract for every mode of cim_gseq (docs/FORMAL_NET2_PLAN.md): the machine of formal/contract.sv (frozen, dense and general modes) with ResNet8's
// convolutions, its final layer, additions and pooling. Cycle by cycle: we_o an engine input write, go_o a pass start, busy_o and done_o as at the sequencer's
// ports. An addition or a pooling makes no write and no pass: it is a fixed wait, counted from the cycle in which a layer in its place would make its first write.
module contract_all (
    input  logic        clk_i, rst_ni, start_i,
    input  logic [3:0]  nops_i,
    output logic [3:0]  lay_o,                        // the record the contract needs now
    input  logic [31:0] w0_i, w6_i, w7_i,             // its words 0, 6 and 7
    output logic        legal_o,                      // the record is legal (assumptions E3 to E9)
    output logic        we_o, wbank_o, go_o, gbank_o, busy_o, done_o);

  // ---- the five numbers, and the reuse of a bank (T3)
  localparam int FIRST = 14, NEXT = 37, WRITE_TO_GO = 1, ENGINE = 9, BUSY_LOW = 32, REUSE = 3;
  // ---- the three numbers of the other operations: cycles of an addition beyond its H * H * C / 2 element pairs; of the pooling; the final layer ends sooner by
  localparam int ADD_MORE = 14, POOL = 526, FC_LESS = 3;

  // ---- what the record says (SEQ_SPEC.md section 4)
  logic        dense, general, older, fc, add, pool, waits;   // older: ResNet8's convolutions; waits: no engine passes
  logic [1:0]  h, cin;                                // map size 8 << h; input channels 3 (the image), 16, 32, 64
  logic [13:0] len;                                   // cycles of an addition or a pooling
  logic [6:0]  R, C, ow, oh, taps, nt, wpp, rtaps, words;  // nt: taps per row tile; wpp: words per tap; words: of the row tile being written
  logic [2:0]  mode;
  assign dense   = (w0_i[1:0] == 2'd0) && w6_i[0];
  assign general = (w0_i[1:0] == 2'd0) && w6_i[25];
  assign older   = (w0_i[1:0] == 2'd0) && !w6_i[0] && !w6_i[25];
  assign add     = (w0_i[1:0] == 2'd1);
  assign pool    = (w0_i[1:0] == 2'd2);
  assign fc      = (w0_i[1:0] == 2'd3);
  assign waits   = add || pool;
  assign h    = w0_i[7:6];
  assign cin  = w0_i[5:4];
  assign len  = pool ? 14'(POOL) : 14'(((14'd32 << (2 * h)) * 14'((w0_i[18:13] + 7'd1) >> 4)) << 4) + 14'(ADD_MORE);       // 64 * 4^h positions, Cout / 2 pairs each
  assign R    = (dense || general) ? {1'b0, w6_i[24:23], w0_i[22:19]} : {3'b000, w0_i[22:19]};
  assign C    = (dense || general) ? {1'b0, w6_i[6:1]} : {4'b0000, w0_i[25:23]};
  assign ow   = general ? 7'(w7_i[5:0]) + 7'd1 : older ? 7'd8 << h >> w0_i[3] : 7'd1;
  assign oh   = general ? 7'(w7_i[11:6]) + 7'd1 : older ? 7'd8 << h >> w0_i[3] : 7'd1;
  assign taps = general ? 7'(w7_i[17:12]) + 7'd1 : w0_i[2] ? 7'd9 : 7'd1;
  assign mode = general ? w7_i[24:22] : (cin == 2'd0) ? 3'd0 : 3'(cin) + 3'd1;                                    // the image: as a byte map, 3 bytes a tap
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
  logic tiles_ok, legal_dg, legal_old;                  // R row tiles hold the taps; a record of the dense or general mode (as in contract.sv); of the others
  assign tiles_ok  = (13'(R) * 13'(nt) >= 13'(taps)) && ((13'(R) - 13'd1) * 13'(nt) < 13'(taps));
  assign legal_dg  = (w0_i[3:0] == 4'd0) && (w6_i[0] != w6_i[25]) && (R != 7'd0) && (dense ? (C != 7'd0) :
                   ((C == 7'd1) || (C == 7'd2) || (C == 7'd4)) && (mode <= 3'd4) && (20'(ow) * 20'(oh) * 20'(C) <= 20'd1024) && tiles_ok);
  assign legal_old = !w6_i[0] && !w6_i[25] && (
                   older ? (h != 2'd3) && (w0_i[2] || (cin != 2'd0)) && ((C == 7'd1) || (C == 7'd2) || (C == 7'd4)) && (R != 7'd0) && tiles_ok &&           // E6
                           !((h == 2'd2) && (cin >= 2'd2)) && (20'(ow) * 20'(oh) * 20'(C) <= 20'd1024) :
                   add   ? (w0_i[3:2] == 2'd0) && (h != 2'd3) && ((w0_i[18:13] == 6'd15) || (((w0_i[18:13] == 6'd31) || (w0_i[18:13] == 6'd63)) && (h != 2'd2))) :    // E7
                   fc    ? (w0_i[3:2] == 2'd0) && (cin == 2'd3) && (R == 7'd1) && (C == 7'd1) : (w0_i[3:2] == 2'd0));                                             // E9, E8
  assign legal_o   = (dense || general) ? legal_dg : legal_old;

  // ---- state
  logic [3:0]  nops;
  logic [13:0] lead, low;                             // cycles until the layer's first write; until busy_o falls (0: no end in sight)
  logic        w_on;                                  // the layer has writes left
  logic        w_bank, i_bank;                        // bank of the vector being written; of the next pass
  logic [1:0]  used, full;                            // the bank holds (part of) a vector whose pass has not started; all of it
  logic [1:0]  cool [2];                              // cycles until a bank whose pass has started may be written
  logic [3:0]  gap;                                   // cycles until the engine is ready
  logic        v_end, l_end, last_go, skip, fin;      // this write ends a vector; the layer's writes; this pass is the layer's last; a wait begins; the record is done
  logic [13:0] to_next, to_low;                       // from this cycle to the next layer's first write, and to busy_o low

  assign we_o    = busy_o && w_on && !waits && (lead == 14'd0) && ((w_k != 6'd0) || (!used[w_bank] && (cool[w_bank] == 2'd0)));   // T1, T2, T3, T5
  assign wbank_o = w_bank;
  assign go_o    = full[i_bank] && (gap == 4'd0);                                                                       // T4
  assign gbank_o = i_bank;
  assign v_end   = (7'(w_k) + 7'd1 == words);
  assign l_end   = v_end && (7'(w_r) + 7'd1 == R) && (7'(w_c) + 7'd1 == C) && (7'(w_ox) + 7'd1 == ow) && (7'(w_oy) + 7'd1 == oh);
  assign last_go = go_o && !w_on && !full[~i_bank];
  assign skip    = busy_o && w_on && waits && (lead == 14'd0);
  assign fin     = last_go || skip;
  assign to_next = skip ? len : fc ? 14'(NEXT - FC_LESS) : 14'(NEXT);
  assign to_low  = skip ? len - 14'(NEXT - BUSY_LOW) : fc ? 14'(BUSY_LOW - FC_LESS) : 14'(BUSY_LOW);

  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      busy_o <= 1'b0; done_o <= 1'b0; lay_o <= '0; nops <= '0; lead <= '0; low <= '0; w_on <= 1'b0; {w_oy, w_ox, w_c, w_r, w_k} <= '0;
      w_bank <= 1'b0; i_bank <= 1'b0; used <= '0; full <= '0; cool[0] <= '0; cool[1] <= '0; gap <= '0;
    end else begin
      done_o <= 1'b0;
      if (lead != 14'd0) lead <= lead - 14'd1;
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
      end
      if (fin) begin
        if (lay_o + 4'd1 == nops) begin low <= to_low - 14'd1; w_on <= 1'b0; end
        else begin lay_o <= lay_o + 4'd1; lead <= to_next - 14'd1; w_on <= 1'b1; {w_oy, w_ox, w_c, w_r, w_k} <= '0; w_bank <= 1'b0; i_bank <= 1'b0; end
      end
      if (low != 14'd0) begin
        low <= low - 14'd1;
        if (low == 14'd1) begin busy_o <= 1'b0; done_o <= 1'b1; end
      end
      if (start_i && !busy_o) begin
        busy_o <= 1'b1; nops <= nops_i; lay_o <= '0; lead <= 14'(FIRST - 1); w_on <= 1'b1; {w_oy, w_ox, w_c, w_r, w_k} <= '0; w_bank <= 1'b0; i_bank <= 1'b0;
      end
    end
  end
endmodule

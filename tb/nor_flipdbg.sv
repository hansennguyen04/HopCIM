// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// Investigation of gate N8 (h), the single-sense flip (docs/nor/NOR_RESULTS.md): bound into cim_engine of a copy of
// the microphone bench (D4) by sim/run_nor_flipdbg.sh; prints the input that meets the flipped weight bit. Drives nothing.
// investigation only (N8 h, single flip): prints the input that meets the flipped weight bit
module flipdbg (input logic clk_i, input logic fi, input logic [6:0] tile, input logic bank, input logic [23:0] x0b0, input logic [23:0] x0b1);
  logic fi_q = 1'b0;
  always @(posedge clk_i) begin
    fi_q <= fi;
    if (fi && !fi_q) $display("FLIPDBG t=%0t ns: tile %0d, bank %0d, input row 0 = %0d (bank 0: %0d, bank 1: %0d)", $time, tile, bank,
                              bank ? $signed(x0b1) : $signed(x0b0), $signed(x0b0), $signed(x0b1));
  end
endmodule
bind cim_engine flipdbg i_flipdbg (.clk_i(clk_i), .fi(i_nor.fi_now), .tile(7'(tile_q)), .bank(xbank_q), .x0b0(24'(g_xlane[0].xm[0])), .x0b1(24'(g_xlane[0].xm[8])));

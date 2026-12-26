// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// Differential trace for gate N3 (docs/nor/NOR_GATES.md): bound into cim_engine and cim_seq of BOTH builds, the baseline
// (git archive 50aff35) and the NOR-flash branch, by sim/run_nor_diff.sh; it only reads ports and signals that exist in
// both. Simulation only; drives nothing. Lines (cycles relative to the first engine pass of the run, so that the longer
// weight loading of the flash, which ends before any pass, does not count):
//   P <cycle> <tile> <width> <accumulate> <bank>        an engine pass is accepted
//   R <cycle> <res0> .. <res15>                          its done, with the 16 results (the accumulations)
//   D <cycle> <dwu0> .. <dwu6>                           a depthwise-unit pass is done, with its 7 sums
//   L <cycle> <class> <logit0> .. <logit11>              a sequencer run is done: its class and logits
`timescale 1ns / 1ps

package nor_trace_pkg;
  longint unsigned origin = 0;                      // each binder counts edges itself (no race on a shared counter)
  bit started = 1'b0;
  int fd = 0;
  function automatic void open_file();
    string fn;
    if (fd == 0) begin
      if (!$value$plusargs("NOR_TRACE=%s", fn)) fn = "nor_trace.txt";
      fd = $fopen(fn, "w");
    end
  endfunction
endpackage

module nor_trace_eng #(parameter int unsigned TW = 7) (
    input logic clk_i, input logic start_i, input logic ready_o, input logic [TW-1:0] tile_i, input logic [4:0] xbits_i,
    input logic accum_i, input logic xbank_i, input logic done_o, input logic signed [47:0] res_o [16]
);
  import nor_trace_pkg::*;
  longint unsigned now = 0;
  initial open_file();
  always @(posedge clk_i) begin
    if (start_i && ready_o) begin
      if (!started) begin started = 1'b1; origin = now; end
      $fwrite(fd, "P %0d %0d %0d %0d %0d\n", now - origin, tile_i, xbits_i, accum_i, xbank_i);
    end
    if (done_o && started) begin
      $fwrite(fd, "R %0d", now - origin);
      for (int n = 0; n < 16; n++) $fwrite(fd, " %0d", res_o[n]);
      $fwrite(fd, "\n");
    end
    now++;
  end
  final if (fd != 0) $fclose(fd);
endmodule

module nor_trace_seq (
    input logic clk_i, input logic dwu_done, input logic signed [19:0] dwu_res [7], input logic done_o,
    input logic [3:0] class_o, input logic [7:0] logit [16]
);
  import nor_trace_pkg::*;
  longint unsigned now = 0;
  initial open_file();
  always @(posedge clk_i) begin
    if (dwu_done && started) begin
      $fwrite(fd, "D %0d", now - origin);
      for (int i = 0; i < 7; i++) $fwrite(fd, " %0d", dwu_res[i]);
      $fwrite(fd, "\n");
    end
    if (done_o && started) begin
      $fwrite(fd, "L %0d %0d", now - origin, class_o);
      for (int i = 0; i < 12; i++) $fwrite(fd, " %0d", $signed(logit[i]));
      $fwrite(fd, "\n");
    end
    now++;
  end
endmodule

bind cim_engine nor_trace_eng #(.TW(TW)) u_nor_trace (.clk_i, .start_i, .ready_o, .tile_i, .xbits_i, .accum_i, .xbank_i,
    .done_o, .res_o);
`ifndef NOR_TRACE_NO_SEQ
bind cim_seq nor_trace_seq u_nor_trace (.clk_i, .dwu_done, .dwu_res, .done_o, .class_o, .logit);
`endif

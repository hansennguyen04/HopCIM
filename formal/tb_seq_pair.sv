// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// Theorem 3 (formal/seq_pair.sv) in simulation: two copies with different random data and different earlier runs, then started together with the same settings.  +N=<rounds>
// +SILENT: in the runs started together, copy a hears silence and copy b does not.
`timescale 1ns / 1ps
module tb_seq_pair;
  import seq_formal_pkg::*;
  logic clk = 0; always #5 clk = !clk;
  logic start_a = 0, wp_a = 0, only_a = 0, frame_a = 0, reset_a = 0, start_b = 0, wp_b = 0, only_b = 0, frame_b = 0, reset_b = 0; logic [3:0] stop_a = 0, stop_b = 0; data_t d_a = '0, d_b = '0;
  logic [15:0] loud_a = 100, loud_b = 200;
  always @(negedge clk) begin
    d_a <= {$urandom, $urandom, $urandom, $urandom, $urandom, $urandom, $urandom, $urandom}; d_a.bmax <= loud_a;
    d_b <= {$urandom, $urandom, $urandom, $urandom, $urandom, $urandom, $urandom, $urandom}; d_b.bmax <= loud_b;
  end
  seq_pair m (.*);
  function automatic logic [15:0] loud(); return (($urandom % 3) == 0) ? 16'($urandom) & 16'h8001 : 16'($urandom); endfunction
  int N = 20, joined = 0, kept = 0;
  initial begin
    void'($value$plusargs("N=%d", N));
    repeat (4000) @(negedge clk);
    for (int i = 0; i < N; i++) begin
      fork
        repeat ($urandom % 3) begin                                                          // earlier runs, each copy its own
          wp_a = $urandom; only_a = $urandom; frame_a = $urandom; reset_a = $urandom; stop_a = 4'($urandom % 5); loud_a = loud(); start_a = 1; @(negedge clk) start_a = 0; while (m.busy_a) @(negedge clk);
          repeat ($urandom % 4) @(negedge clk);
        end
        repeat ($urandom % 3) begin
          wp_b = $urandom; only_b = $urandom; frame_b = $urandom; reset_b = $urandom; stop_b = 4'($urandom % 5); loud_b = loud(); start_b = 1; @(negedge clk) start_b = 0; while (m.busy_b) @(negedge clk);
          repeat ($urandom % 4) @(negedge clk);
        end
      join
      wp_a = $urandom; only_a = $urandom; frame_a = $urandom; stop_a = $urandom; loud_a = loud(); loud_b = loud(); reset_a = $urandom; reset_b = $urandom;
      if ($test$plusargs("SILENT")) begin wp_a = 1; reset_a = 1; reset_b = 1; loud_a = 0; loud_b = 16'd1000; end
      wp_b = wp_a; only_b = only_a; frame_b = frame_a; stop_b = stop_a; start_a = 1; start_b = 1; @(negedge clk);
      start_a = 0; start_b = 0; joined++;
      while (m.busy_a && m.busy_b) begin if (!m.a.dut.lg_done) begin start_a = $urandom; start_b = $urandom; stop_a = $urandom; stop_b = $urandom; wp_a = $urandom; wp_b = $urandom; end    // starts during a run are ignored
        if (m.a.dut.net_on && (m.a.dut.lay == 4'd9)) begin start_a = 0; start_b = 0; end @(negedge clk); if (!m.busy_a || !m.busy_b) begin start_a = 0; start_b = 0; end end
      kept += int'(m.together);
      start_a = 0; start_b = 0; while (m.busy_a || m.busy_b) @(negedge clk);
    end
    $display("%0d rounds, %0d common runs to their end: no assertion failed", joined, kept); $finish;
  end
endmodule

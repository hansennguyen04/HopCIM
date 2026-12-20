// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// The harness of the proof (formal/seq_formal.sv) in simulation, with random data, every statement looked at in every cycle.
//   +COUNTS prints the cycles of each of the 84 settings (Q4), counted here from start_i and busy_o alone;  +N=<runs>: random settings, loudness and pauses, among them silent windows
//   +WRITE: the CPU keeps writing features, parameters and weights during the runs
`timescale 1ns / 1ps
module tb_seq_all;
  import seq_formal_pkg::*;
  logic clk = 0; always #5 clk = !clk;
  logic start = 0, wp = 0, wp_only = 0, wp_frame = 0, wp_reset = 0; logic [3:0] stop = 0; data_t d = '0;
  logic [15:0] loud = 100;
  always @(negedge clk) begin
    d <= {$urandom, $urandom, $urandom, $urandom, $urandom, $urandom, $urandom, $urandom}; d.bmax <= loud;
    if (m.busy && !$test$plusargs("WRITE")) begin d.feat_we <= 0; d.prm_we <= 0; d.dws_we <= 0; d.w_we <= 0; end
  end
  seq_formal m (.*);
  int runs = 0;
  task automatic go1(output int n);                    // one run; n: cycles from start_i to busy_o low
    @(negedge clk) start = 1; @(negedge clk) start = 0; n = 1; while (m.busy) begin @(negedge clk) n++; end
    runs++;
  endtask
  initial begin
    int n;
    repeat (4000) @(negedge clk);                      // random weights, parameters and features first
    if ($test$plusargs("COUNTS")) begin
      for (int s = 0; s < 16; s++) begin stop = 4'(s); go1(n); $display("setting wp 0 only 0 frame 0 all 0 stop %0d cycles %0d", s, n); end
      stop = 0; wp = 1; wp_reset = 1; go1(n); wp_reset = 0;                                 // a first window path, so that "not changed" is possible
      for (int o = 1; o >= 0; o--) for (int s = 0; s < (o ? 1 : 16); s++) for (int k = 0; k < 4; k++) begin
        wp_only = o[0]; stop = 4'(s); wp_frame = k[0]; wp_reset = k[1]; loud = 16'd100; go1(n);
        $display("setting wp 1 only %0d frame %0d all %0d stop %0d cycles %0d", o, k[0], m.all_rows, s, n);
      end
    end else begin
      int N = 20; void'($value$plusargs("N=%d", N));
      for (int i = 0; i < N; i++) begin
        wp = $urandom % 2; wp_only = ($urandom % 3) == 0; wp_frame = $urandom; wp_reset = ($urandom % 4) == 0; stop = $urandom;
        case ($urandom % 4) 0: loud = 16'($urandom); 1: loud = 16'($urandom) & 16'h8001; default: ; endcase      // the second kind is silent: at most 1
        go1(n);
        repeat ($urandom % 30) @(negedge clk);
      end
      $display("%0d random runs: no assertion failed", runs);
    end
    $finish;
  end
endmodule

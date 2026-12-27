// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// Gate V9 (i) of docs/nor/NOR2_GATES.md: counts the engine passes and the depthwise-store reads of a run. Bound into both
// builds, the original (git archive 50aff35) and the NOR-flash branch, by sim/run_nor_system.sh; it reads only signals that
// exist in both and drives nothing.
module nor_count_eng (input logic clk_i, rst_ni, start_i, ready_o);
  longint n = 0;
  always @(posedge clk_i) if (rst_ni && start_i && ready_o) n++;
  final $display("NOR_COUNT engine passes %0d", n);
endmodule
module nor_count_dws (input logic clk_i, rst_ni, dl_v);
  longint n = 0;
  always @(posedge clk_i) if (rst_ni && dl_v) n++;
  final $display("NOR_COUNT store reads %0d", n);
endmodule
bind cim_engine nor_count_eng i_nor_count (.clk_i(clk_i), .rst_ni(rst_ni), .start_i(start_i), .ready_o(ready_o));
bind cim_seq nor_count_dws i_nor_count (.clk_i(clk_i), .rst_ni(rst_ni), .dl_v(g_dwu.dl_v));

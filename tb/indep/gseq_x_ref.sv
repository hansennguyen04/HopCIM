// Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
// HopCIM's own sequencer behind the interface of docs/SEQ_SPEC.md: for checking the bench, and for docs/SWEEP_GATES.md. Never part of the kit
// given to an independent implementer (docs/INDEP_GATES.md).
module gseq_x #(parameter int unsigned TW = 9, parameter int unsigned XB = 24) (
    input  logic clk_i, rst_ni, start_i, input logic [3:0] nops_i, output logic busy_o, done_o,
    input  logic dsc_we_i, input logic [6:0] dsc_addr_i, input logic [31:0] dsc_data_i,
    input  logic prm_we_i, input logic [10:0] prm_addr_i, input logic [1:0] prm_field_i, input logic [31:0] prm_data_i,
    input  logic act_we_i, act_re_i, input logic [13:0] act_addr_i, input logic [31:0] act_wdata_i, output logic [31:0] act_rdata_o,
    output logic xw_we_o, xw_bank_o, output logic [5:0] xw_row_o, output logic [7:0] xw_mask_o, output logic [XB-1:0] xw_data_o [8],
    output logic go_o, output logic [TW-1:0] tile_o, output logic accum_o, xbank_o, output logic [4:0] xbits_o,
    input  logic eng_ready_i, eng_done_i, input logic signed [47:0] res_i [16]);
  cim_gseq #(.TW(TW), .XB(XB), .DENSE(1'b1), .GCONV(1'b1)) i (.clk_i, .rst_ni, .start_i, .nops_i, .busy_o, .done_o, .err_o(), .class_o(),
      .dsc_we_i, .dsc_addr_i, .dsc_data_i, .prm_we_i, .prm_addr_i, .prm_field_i, .prm_data_i, .img_we_i(1'b0), .img_addr_i('0), .img_data_i('0),
      .dbg_re_i(act_re_i), .dbg_addr_i(act_addr_i), .dbg_rdata_o(act_rdata_o), .act_we_i, .act_wdata_i, .logit_addr_i('0), .logit_o(),
      .xw_we_o, .xw_bank_o, .xw_row_o, .xw_mask_o, .xw_data_o, .go_o, .tile_o, .accum_o, .xbank_o, .xbits_o, .eng_ready_i, .eng_done_i, .res_i);
endmodule

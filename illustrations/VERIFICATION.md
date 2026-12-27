# Verification of the illustrations

Produced by `src/verify.py` (do not edit). Sections: A, every number a figure prints against its source; B, the structure the figures draw, re-derived from the models, RTL and documents; C, the rendered figures.


## A facts

| | Check | Detail |
|---|---|---|
| PASS | board | 'Nexys A7-100T' vs 'Nexys A7-100T' (hopcim/docs/LIVE_AUDIO.md) |
| PASS | fpga | 'xc7a100t' vs 'xc7a100t' (hopcim/docs/SEQUENCER.md) |
| PASS | clk_mhz | '15.36' vs '15.36' (hopcim/docs/LIVE_AUDIO.md) |
| PASS | mmcm_vco | '100 MHz × 48 / 5' vs '100 MHz × 48 / 5' (hopcim/docs/LIVE_AUDIO.md) |
| PASS | mmcm_div | '62.5' vs '62.5' (hopcim/docs/LIVE_AUDIO.md) |
| PASS | min_clk_mhz | '4.096' vs '4.096' (hopcim/freeze/RESULTS.md) |
| PASS | xheep_commit | 'b3eb3c8' vs 'b3eb3c8' (hopcim/xheep/base.env) |
| PASS | cpu | 'cv32e20' vs 'cv32e20' (hopcim/xheep/patches/0002-Nexys-A7-debug-over-the-on-board-USB-BSCANE2-and-the.patch) |
| PASS | ram_banks | '4' vs '4' (hopcim/xheep/patches/0002-Nexys-A7-debug-over-the-on-board-USB-BSCANE2-and-the.patch) |
| PASS | ram_kib | '32' vs '32' (hopcim/xheep/patches/0002-Nexys-A7-debug-over-the-on-board-USB-BSCANE2-and-the.patch) |
| PASS | cim_base | '0xC004_0000' vs '0xC004_0000' (hopcim/docs/INTEGRATION.md) |
| PASS | cim_window_kib | '256' vs '256' (hopcim/docs/INTEGRATION.md) |
| PASS | irq_line | '3' vs '3' (hopcim/docs/INTEGRATION.md) |
| PASS | mic | 'ADMP421' vs 'ADMP421' (hopcim/docs/LIVE_AUDIO.md) |
| PASS | mic_pins | 'J5' vs 'J5' (hopcim/docs/LIVE_AUDIO.md) |
| PASS | mic_pin_d | 'H5' vs 'H5' (hopcim/docs/LIVE_AUDIO.md) |
| PASS | pdm_mhz | '1.024' vs 1.024 (= n('fs_pdm') / 1e6) |
| PASS | fs_pdm | '1024000' vs 1024000 (data/extract.json:pdm.FS_PDM) |
| PASS | pdm_div | '15' vs '15' (hopcim/rtl/cim_endpoint.sv) |
| PASS | pdm_div_check | '15.36' vs 15.36 (= n('pdm_div') * n('fs_pdm') / 1e6) |
| PASS | fs | '16000' vs 16000 (data/extract.json:pdm.FS_OUT) |
| PASS | fs_khz | '16' vs 16.0 (= n('fs') / 1000) |
| PASS | cic_order | '5' vs 5 (data/extract.json:pdm.N_CIC) |
| PASS | cic_r | '64' vs 64 (data/extract.json:pdm.R) |
| PASS | fir_taps | '15' vs 15 (data/extract.json:pdm.NTAP) |
| PASS | fir_q | '14' vs 14 (data/extract.json:pdm.H_FRAC) |
| PASS | cyc_per_sample | '960' vs 960.0 (= n('clk_mhz') * 1e6 / n('fs')) |
| PASS | ring | '1024' vs '1024' (hopcim/docs/INTEGRATION.md) |
| PASS | hop | '320' vs 320 (data/extract.json:mfcc.HOP) |
| PASS | hop_ms | '20' vs 20.0 (= 1000 * n('hop') / n('fs')) |
| PASS | win | '480' vs 480 (data/extract.json:mfcc.WIN) |
| PASS | win_ms | '30' vs 30.0 (= 1000 * n('win') / n('fs')) |
| PASS | nfft | '512' vs 512 (data/extract.json:mfcc.NFFT) |
| PASS | n1 | '16' vs 16 (data/extract.json:mfcc.N1) |
| PASS | n2 | '32' vs 32 (data/extract.json:mfcc.N2) |
| PASS | nmel | '40' vs 40 (data/extract.json:mfcc.NMEL) |
| PASS | nmfcc | '10' vs 10 (data/extract.json:mfcc.NMFCC) |
| PASS | nfr | '49' vs 49 (data/extract.json:mfcc.NFR) |
| PASS | ns | '16000' vs 16000 (data/extract.json:mfcc.NS) |
| PASS | block_ring | '50' vs '50' (hopcim/docs/WINDOW_PATH.md) |
| PASS | hop_cycles | '307,200' vs '307,200' (hopcim/docs/LIVE_AUDIO.md) |
| PASS | hop_cycles_calc | '307200' vs 307200.0 (= n('clk_mhz') * 1e6 * n('hop') / n('fs')) |
| PASS | hop_cycles_4m | '81,920' vs '81,920' (hopcim/docs/BASELINE_S.md) |
| PASS | hop_cycles_4m_calc | '81920' vs 81920.0 (= n('min_clk_mhz') * 1e6 * n('hop') / n('fs')) |
| PASS | margin_4m | '1,848' vs '1,848' (hopcim/docs/BASELINE_S.md) |
| PASS | margin_4m_calc | '1848' vs 1848 (= n('hop_cycles_4m') - n('worst_hop')) |
| PASS | w_f1 | '17' vs 17 (data/extract.json:mfcc.widths.F1) |
| PASS | w_f3 | '17' vs 17 (data/extract.json:mfcc.widths.F3) |
| PASS | w_mel | '22' vs 22 (data/extract.json:mfcc.widths.MEL) |
| PASS | w_dct | '14' vs 14 (data/extract.json:mfcc.widths.DCT) |
| PASS | p_f1 | '32' vs 32 (data/extract.json:passes.fe_frame_per_tile.0) |
| PASS | p_f3 | '16' vs 16 (data/extract.json:passes.fe_frame_per_tile.1) |
| PASS | p_mel | '4' vs 4 (= n('p_mel00') + n('p_mel01') + n('p_mel11') + n('p_mel12')) |
| PASS | p_mel00 | '1' vs 1 (data/extract.json:passes.fe_frame_per_tile.2) |
| PASS | p_mel01 | '1' vs 1 (data/extract.json:passes.fe_frame_per_tile.3) |
| PASS | p_mel11 | '1' vs 1 (data/extract.json:passes.fe_frame_per_tile.4) |
| PASS | p_mel12 | '1' vs 1 (data/extract.json:passes.fe_frame_per_tile.5) |
| PASS | p_dct | '2' vs 2 (= n('p_d1') + n('p_d2')) |
| PASS | p_d1 | '1' vs 1 (data/extract.json:passes.dct_per_row_per_tile.6) |
| PASS | p_d2 | '1' vs 1 (data/extract.json:passes.dct_per_row_per_tile.7) |
| PASS | p_fe_frame | '52' vs 52 (data/extract.json:passes.fe_frame_total) |
| PASS | p_fe_total | '54' vs '54' (hopcim/docs/MFCC_INT_SPEC.md) |
| PASS | p_fe_total_calc | '54' vs 54 (= n('p_fe_frame') + n('p_dct')) |
| PASS | fe_tiles | '8' vs '8' (hopcim/docs/MFCC_INT_SPEC.md) |
| PASS | eng_cyc_fe | '932' vs '932' (hopcim/docs/MFCC_INT_SPEC.md) |
| PASS | eng_cyc_fe_calc | '932' vs 932 (= n('p_f1')*max(8,n('w_f1')) + n('p_f3')*max(8,n('w_f3')) + n('p_mel')*max(8,n('w_mel')) + n('p_dct')*max(8,n('w_dct'))) |
| PASS | sh_f1 | '11' vs '11' (hopcim/model/mfcc_int.py) |
| PASS | sh_tw | '14' vs '14' (hopcim/model/mfcc_int.py) |
| PASS | sh_f3 | '9' vs '9' (hopcim/model/mfcc_int.py) |
| PASS | bins | '128' vs '128' (hopcim/model/cim_map.py) |
| PASS | mel_lo_bin | '1' vs 1 (data/extract.json:mfcc.mel_band_bins.0) |
| PASS | mel_hi_bin | '127' vs 127 (data/extract.json:mfcc.mel_band_bins.1) |
| PASS | k16 | '1374529' vs 1374529 (data/extract.json:mfcc.K16) |
| PASS | ln2q16 | '45426' vs 45426 (data/extract.json:mfcc.LN2_Q16) |
| PASS | floor_q8 | '-3537' vs -3537 (data/extract.json:mfcc.FLOOR_Q8) |
| PASS | rq_m | '808325' vs 808325 (data/extract.json:mfcc.RQ_M) |
| PASS | rq_f | '44' vs 44 (data/extract.json:mfcc.RQ_F) |
| PASS | in_zp | '83' vs 83 (data/extract.json:network.in_zp) |
| PASS | fe_lat_max | '7,476' vs '7476' (hopcim/sim/logs/fe_tb.log) |
| PASS | fe_lat_min | '528' vs '528' (hopcim/sim/logs/fe_tb.log) |
| PASS | fe_lat_mean | '6,996' vs '6996' (hopcim/sim/logs/fe_tb.log) |
| PASS | ex_clip | 'yes/022cd682_nohash_0.wav' vs 'yes/022cd682_nohash_0.wav' (data/extract.json:example.clip) |
| PASS | ex_frame | '22' vs 22 (data/extract.json:example.frame) |
| PASS | ex_sh | '13' vs 13 (data/extract.json:example.block_exponent) |
| PASS | ex_clipmax | '8,022' vs 8022 (data/extract.json:example.clip_max) |
| PASS | ex_lmx16 | '849,985' vs 849985 (data/extract.json:example.lmx16) |
| PASS | ex_class | 'yes' vs 'yes' (data/extract.json:example.class_name) |
| PASS | ex_logit_yes | '125' vs 125 (data/extract.json:example.logits.9) |
| PASS | survey_clips | '98' vs 98 (data/extract.json:survey.clips) |
| PASS | survey_frames | '4,802' vs 4802 (data/extract.json:survey.frames) |
| PASS | wp_new | '207' vs '207' (hopcim/sim/logs/stream_tb_cim_s.log) |
| PASS | wp_all_min | '4,678' vs '4678' (hopcim/sim/logs/stream_tb_cim_s.log) |
| PASS | wp_all_max | '4,719' vs '4719' (hopcim/sim/logs/stream_tb_cim_s.log) |
| PASS | wpnet_new | '68,046' vs '68046' (hopcim/sim/logs/stream_tb_cim_s.log) |
| PASS | wpnet_all | '72,558' vs '72558' (hopcim/sim/logs/stream_tb_cim_s.log) |
| PASS | lraw_copy | '40' vs '40' (hopcim/docs/WINDOW_PATH.md) |
| PASS | tiles | '128' vs '128' (hopcim/rtl/cim_endpoint.sv) |
| PASS | rows | '64' vs '64' (hopcim/docs/ENGINE_SPEC.md) |
| PASS | cols | '16' vs '16' (hopcim/rtl/cim_engine.sv) |
| PASS | lanes | '8' vs '8' (hopcim/rtl/cim_engine.sv) |
| PASS | accw | '48' vs '48' (hopcim/rtl/cim_engine.sv) |
| PASS | xb_max | '24' vs '24' (hopcim/rtl/cim_engine.sv) |
| PASS | d_min | '8' vs '8' (hopcim/docs/ENGINE_SPEC.md) |
| PASS | d_lat | '5' vs '5' (hopcim/docs/ENGINE_SPEC.md) |
| PASS | bank_lanes | '8' vs '8' (hopcim/docs/ENGINE_SPEC.md) |
| PASS | bank_cols | '4' vs '4' (hopcim/docs/ENGINE_SPEC.md) |
| PASS | bram_banks | '32' vs 32 (= n('bank_lanes') * n('bank_cols')) |
| PASS | aw | 'TW + 3' vs 'TW + 3' (hopcim/rtl/cim_engine.sv) |
| PASS | bram_words | '1,024' vs 1024 (= 2 ** (int(__import__('math').log2(n('tiles'))) + 3)) |
| PASS | bram_tiles | '32' vs '32' (hopcim/docs/SEQUENCER.md) |
| PASS | dsp | '128' vs '128' (hopcim/docs/ENGINE_SPEC.md) |
| PASS | x_banks | 'two' vs 'two' (hopcim/rtl/cim_engine.sv) |
| PASS | weights_kib | '128' vs 128.0 (= n('tiles') * n('rows') * n('cols') / 1024) |
| PASS | tile_kib | '1' vs 1.0 (= n('rows') * n('cols') / 1024) |
| PASS | x_lock | '10' vs '10' (hopcim/docs/INTEGRATION.md) |
| PASS | t_conv1 | '8' vs 8 (data/extract.json:tiles.T_CONV1) |
| PASS | t_fc | '68' vs 68 (data/extract.json:tiles.T_FC) |
| PASS | t_dw0 | '12' vs 12 (data/extract.json:tiles.t_dw.0) |
| PASS | t_dw1 | '26' vs 26 (data/extract.json:tiles.t_dw.1) |
| PASS | t_dw2 | '40' vs 40 (data/extract.json:tiles.t_dw.2) |
| PASS | t_dw3 | '54' vs 54 (data/extract.json:tiles.t_dw.3) |
| PASS | t_pw0 | '22' vs 22 (data/extract.json:tiles.t_pw.0) |
| PASS | t_pw1 | '36' vs 36 (data/extract.json:tiles.t_pw.1) |
| PASS | t_pw2 | '50' vs 50 (data/extract.json:tiles.t_pw.2) |
| PASS | t_pw3 | '64' vs 64 (data/extract.json:tiles.t_pw.3) |
| PASS | tiles_used | '69' vs 69 (data/extract.json:tiles.n_used) |
| PASS | tiles_free | '59' vs 59 (data/extract.json:tiles.n_free) |
| PASS | net_tiles | '61' vs 61 (= n('tiles_used') - n('fe_tiles')) |
| PASS | n_weights | '22,016' vs 22016 (data/extract.json:network.n_weights) |
| PASS | n_bias | '588' vs 588 (data/extract.json:network.n_bias) |
| PASS | macs | '2,656,768' vs 2656768 (data/extract.json:network.macs_total) |
| PASS | macs_conv1 | '320,000' vs 320000 (data/extract.json:network.macs.L0) |
| PASS | macs_dw | '72,000' vs 72000 (data/extract.json:network.macs.dw) |
| PASS | macs_pw | '512,000' vs 512000 (data/extract.json:network.macs.pw) |
| PASS | macs_fc | '768' vs 768 (data/extract.json:network.macs.fc) |
| PASS | w_conv1 | '2,560' vs 2560 (data/extract.json:network.layers.L0.n_w) |
| PASS | w_dw | '576' vs 576 (data/extract.json:network.layers.L1.n_w) |
| PASS | w_pw | '4,096' vs 4096 (data/extract.json:network.layers.L2.n_w) |
| PASS | w_fc | '768' vs 768 (data/extract.json:network.layers.L9.n_w) |
| PASS | w_dw_all | '2,304' vs 2304 (= 4 * n('w_dw')) |
| PASS | zp_act | '-128' vs -128 (data/extract.json:network.layers.L1.zin) |
| PASS | zp_logit | '14' vs 14 (data/extract.json:network.layers.L9.zout) |
| PASS | xb_net | '9' vs 9 (data/extract.json:network.XB) |
| PASS | conv1_xmin | '-211' vs -211 (data/extract.json:survey.net_x_range_conv1.0) |
| PASS | pw_xmax | '255' vs 255 (data/extract.json:survey.net_x_range_other.1) |
| PASS | p_conv1 | '500' vs 500 (data/extract.json:passes.net_per_layer.L0) |
| PASS | p_dw | '1,250' vs 1250 (data/extract.json:passes.net_per_layer.L1) |
| PASS | p_pw | '500' vs 500 (data/extract.json:passes.net_per_layer.L2) |
| PASS | p_fc | '1' vs 1 (data/extract.json:passes.net_per_layer.L9) |
| PASS | p_net | '7,501' vs 7501 (data/extract.json:passes.net_total) |
| PASS | p_net_formula | '7501' vs 7501 (data/extract.json:passes.net_formula) |
| PASS | positions | '125' vs 125 (= 25 * 5) |
| PASS | eng_busy_net | '67,509' vs 67509 (= n('p_net') * n('xb_net')) |
| PASS | params | '640' vs '640' (hopcim/docs/SEQUENCER.md) |
| PASS | act_bytes | '8,000' vs '8,000' (hopcim/docs/SEQUENCER.md) |
| PASS | tag_fifo | '4' vs '4' (hopcim/docs/SEQUENCER.md) |
| PASS | feat_ring_bytes | '12' vs '12' (hopcim/docs/SEQUENCER.md) |
| PASS | gated_pct | '50.5' vs '50.5' (hopcim/docs/BASELINE_S.md) |
| PASS | cyc_L0 | '4,533' vs '4533' (hopcim/sim/logs/seq_tb_cim_s.log) |
| PASS | cum_L1 | '15806' vs '15806' (hopcim/sim/logs/seq_tb_cim_s.log) |
| PASS | cum_L2 | '20337' vs '20337' (hopcim/sim/logs/seq_tb_cim_s.log) |
| PASS | cum_L8 | '67749' vs '67749' (hopcim/sim/logs/seq_tb_cim_s.log) |
| PASS | cyc_dw | '11,273' vs 11273 (= n('cum_L1') - n('cyc_L0')) |
| PASS | cyc_pw | '4,531' vs 4531 (= n('cum_L2') - n('cum_L1')) |
| PASS | cyc_fc | '92' vs 92 (= n('cyc_net_s') - n('cum_L8')) |
| PASS | cyc_net_s | '67,841' vs '67841' (hopcim/sim/logs/seq_tb_cim_s.log) |
| PASS | cyc_net_s_sum | '67841' vs 67841 (= n('cyc_L0') + 4 * n('cyc_dw') + 4 * n('cyc_pw') + n('cyc_fc')) |
| PASS | cyc_net_board | '67,909' vs '67,909' (hopcim/freeze/RESULTS.md) |
| PASS | worst_hop | '80,072' vs '80072' (hopcim/sim/logs/mic_tb_cim_div4_s_hm.log) |
| PASS | mean_hop | '76,498' vs '76498' (hopcim/sim/logs/mic_tb_cim_div4_s_hm.log) |
| PASS | cpu_active | '263' vs '263' (hopcim/freeze/board/logs/hopcim_live_nexys_board_20261105_231010.uart.log) |
| PASS | decisions_10s | '500' vs '500' (hopcim/freeze/RESULTS.md) |
| PASS | accuracy | '91.80' vs '91.80' (hopcim/docs/NETWORK.md) |
| PASS | stage_sum | '80,036' vs 80036 (= n('fe_lat_max') + n('wp_all_max') + n('cyc_net_s')) |
| PASS | eng_busy_pct | '99.5' vs 99.5 (= round(100 * n('eng_busy_net') / n('cyc_net_s'), 1)) |
| PASS | hop_util | '26' vs 26 (= round(100 * n('worst_hop') / n('hop_cycles'))) |
| PASS | hop_util_4m | '97.7' vs 97.7 (= round(100 * n('worst_hop') / n('hop_cycles_4m'), 1)) |
| PASS | util_conv1 | '62.5' vs 62.5 (= round(100 * n('w_conv1') / (4 * 1024), 1)) |
| PASS | util_dw | '5.6' vs 5.6 (= round(100 * n('w_dw') / (10 * 1024), 1)) |
| PASS | util_pw | '100' vs 100 (= round(100 * n('w_pw') / (4 * 1024))) |
| PASS | util_fc | '75' vs 75 (= round(100 * n('w_fc') / 1024)) |
| PASS | dw_tile_kib | '40' vs 40 (= 4 * 10 * n('rows') * n('cols') // 1024) |
| PASS | dw_kib | '2.25' vs 2.25 (= n('w_dw_all') / 1024) |
| PASS | pad_top | '4' vs '4' (hopcim/model/cim_net_map.py) |
| PASS | pad_left | '1' vs '1' (hopcim/model/cim_net_map.py) |
| PASS | rq_stages | '5' vs '5' (hopcim/docs/SEQUENCER.md) |
| PASS | pace_s | 'max(9, ceil(outputs / 2))' vs 'max(9, ceil(outputs / 2))' (hopcim/docs/BASELINE_S.md) |
| PASS | prm_bias | '24' vs '24' (hopcim/docs/SEQUENCER.md) |
| PASS | prm_qm | '31' vs '31' (hopcim/docs/SEQUENCER.md) |
| PASS | lraw_ring_bram | '2' vs '2' (hopcim/docs/WINDOW_PATH.md) |
| PASS | dw_groups | '10' vs 10 (= -(-64 // 7)) |
| PASS | off_regs | '0x0_0000' vs '0x0_0000' (hopcim/docs/INTEGRATION.md) |
| PASS | off_x | '0x0_1000' vs '0x0_1000' (hopcim/docs/INTEGRATION.md) |
| PASS | off_samples | '0x0_2000' vs '0x0_2000' (hopcim/docs/INTEGRATION.md) |
| PASS | off_lraw | '0x0_3000' vs '0x0_3000' (hopcim/docs/INTEGRATION.md) |
| PASS | off_feat | '0x0_4000' vs '0x0_4000' (hopcim/docs/INTEGRATION.md) |
| PASS | off_logits | '0x0_5000' vs '0x0_5000' (hopcim/docs/INTEGRATION.md) |
| PASS | off_params | '0x0_8000' vs '0x0_8000' (hopcim/docs/INTEGRATION.md) |
| PASS | off_act | '0x1_0000' vs '0x1_0000' (hopcim/docs/INTEGRATION.md) |
| PASS | off_weights | '0x2_0000' vs '0x2_0000' (hopcim/docs/INTEGRATION.md) |
| PASS | off_aud | '0x34' vs '0x34' (hopcim/docs/LIVE_AUDIO.md) |
| PASS | map_h | '25' vs 25 (data/extract.json:example.layer_shapes.L0_conv1.0) |
| PASS | map_w | '5' vs 5 (data/extract.json:example.layer_shapes.L0_conv1.1) |
| PASS | map_c | '64' vs 64 (data/extract.json:example.layer_shapes.L0_conv1.2) |
| PASS | ec_f1 | '544' vs '544' (hopcim/docs/MFCC_INT_SPEC.md) |
| PASS | ec_f3 | '272' vs '272' (hopcim/docs/MFCC_INT_SPEC.md) |
| PASS | ec_mel | '88' vs '88' (hopcim/docs/MFCC_INT_SPEC.md) |
| PASS | ec_dct | '28' vs '28' (hopcim/docs/MFCC_INT_SPEC.md) |
| PASS | ec_f1_calc | '544' vs 544 (= n('p_f1') * max(n('d_min'), n('w_f1'))) |
| PASS | ec_f3_calc | '272' vs 272 (= n('p_f3') * max(n('d_min'), n('w_f3'))) |
| PASS | ec_mel_calc | '88' vs 88 (= n('p_mel') * max(n('d_min'), n('w_mel'))) |
| PASS | ec_dct_calc | '28' vs 28 (= n('p_dct') * max(n('d_min'), n('w_dct'))) |
| PASS | ec_frame | '904' vs 904 (= n('ec_f1') + n('ec_f3') + n('ec_mel')) |
| PASS | q8_to_q16 | '256' vs '256' (hopcim/model/mfcc_int.py) |
| PASS | q16_one | '65536' vs '65536' (hopcim/model/mfcc_int.py) |
| PASS | pool_m | '8389' vs '8389' (hopcim/docs/SEQUENCER.md) |
| PASS | pool_s | '20' vs '20' (hopcim/docs/SEQUENCER.md) |
| PASS | weights_kib_net | '21.5' vs 21.5 (= n('n_weights') / 1024) |
| PASS | dct_scale_bits | '256' vs '256' (hopcim/model/cim_map.py) |
| PASS | t_c1e | '11' vs 11 (= n('t_conv1') + 3) |
| PASS | t_dw0e | '21' vs 21 (= n('t_dw0') + 9) |
| PASS | t_dw1e | '35' vs 35 (= n('t_dw1') + 9) |
| PASS | t_dw2e | '49' vs 49 (= n('t_dw2') + 9) |
| PASS | t_dw3e | '63' vs 63 (= n('t_dw3') + 9) |
| PASS | t_pw0e | '25' vs 25 (= n('t_pw0') + 3) |
| PASS | t_pw1e | '39' vs 39 (= n('t_pw1') + 3) |
| PASS | t_pw2e | '53' vs 53 (= n('t_pw2') + 3) |
| PASS | t_pw3e | '67' vs 67 (= n('t_pw3') + 3) |
| PASS | t_free0 | '69' vs 69 (= n('t_fc') + 1) |
| PASS | t_last | '127' vs 127 (= n('tiles') - 1) |
| PASS | row_last | '63' vs 63 (= n('rows') - 1) |
| PASS | dw_rows | '63' vs 63 (= 7 * 9) |
| PASS | dw_last_ch | '63' vs 63 (= n('map_c') - 1) |
| PASS | conv1_rows | '40' vs 40 (= 10 * 4) |
| PASS | frame_last | '479' vs 479 (= n('win') - 1) |
| PASS | nfft_last | '511' vs 511 (= n('nfft') - 1) |
| PASS | pos_last | '124' vs 124 (= n('positions') - 1) |
| PASS | ring_last | '1023' vs 1023 (= n('ring') - 1) |
| PASS | p_wp_all | '98' vs 98 (= n('nfr') * n('p_dct')) |
| PASS | conv1_xmax_doc | '44' vs '44' (hopcim/docs/NETWORK.md) |
| PASS | conv1_xmin_doc | '−211' vs '−211' (hopcim/docs/NETWORK.md) |
| PASS | rg_read | 't0 + 2 + g' vs 't0 + 2 + g' (hopcim/docs/ENGINE_SPEC.md) |
| PASS | bank_release | '7' vs '7' (hopcim/docs/SEQUENCER.md) |
| PASS | rq_mul | '25 × 32' vs '25 × 32' (hopcim/docs/SEQUENCER.md) |
| PASS | lb_words | '128' vs '128' (hopcim/docs/STREAMFUSE_B1.md) |
| PASS | prm_bytes | '7.4' vs '7.4' (hopcim/docs/SEQUENCER.md) |
| PASS | stage_gap | '36' vs 36 (= n('worst_hop') - n('stage_sum')) |
| PASS | hopmon_hops | '150' vs '150' (hopcim/sim/logs/mic_tb_cim_div4_s_hm.log) |
| PASS | hop_def | '320 h .. 320 h + 319' vs '320 h .. 320 h + 319' (hopcim/rtl/cim_audio.sv) |
| PASS | frame_def | '320 (h - 1) .. 320 (h - 1) + 479' vs '320 (h - 1) .. 320 (h - 1) + 479' (hopcim/rtl/cim_audio.sv) |
| PASS | hop_last | '319' vs 319 (= n('hop') - 1) |
| PASS | overlap | '160' vs 160 (= n('win') - n('hop')) |
| PASS | overlap_ms | '10' vs 10.0 (= 1000 * n('overlap') / n('fs')) |
| PASS | fe_back | '640' vs '640' (hopcim/rtl/cim_audio.sv) |
| PASS | fe_back_calc | '640' vs 640 (= n('win') + n('hop') - n('overlap')) |
| PASS | ring_hops | '3.2' vs 3.2 (= n('ring') / n('hop')) |
| PASS | win_blocks | '50' vs 50 (= n('ns') // n('hop')) |
| PASS | win_tail | '160' vs 160 (= n('ns') - ((n('nfr') - 1) * n('hop') + n('win'))) |
| PASS | new_pct | '2' vs 2 (= round(100 * n('hop') / n('ns'))) |
| PASS | dec_per_s | '50' vs 50 (= 1000 // n('hop_ms')) |
| PASS | dec_per_s_board | '50' vs 50 (= n('decisions_10s') // 10) |
| PASS | first_dec | '49' vs '49' (hopcim/rtl/cim_audio.sv) |
| PASS | first_dec_ex | '49' vs 49 (data/extract.json:stream.first_decision_hop) |
| PASS | lraw_row | '(h−1) mod 49' vs '(h−1) mod 49' (hopcim/docs/WINDOW_PATH.md) |
| PASS | wp_chg_pct | '11.7' vs '11.7' (hopcim/docs/WINDOW_PATH.md) |
| PASS | det_run | '5' vs '5' (hopcim/docs/LIVE_AUDIO.md) |
| PASS | det_ms | '100' vs '100' (hopcim/docs/LIVE_AUDIO.md) |
| PASS | det_ms_calc | '100' vs 100 (= n('det_run') * n('hop_ms')) |
| PASS | k_max | '16' vs '16' (hopcim/docs/LIVE_AUDIO.md) |
| PASS | st_hops | '150' vs '150' (hopcim/sim/logs/stream_tb_cim_s.log) |
| PASS | st_hops_ex | '150' vs 150 (data/extract.json:stream.hops) |
| PASS | st_dec | '101' vs '101' (hopcim/sim/logs/stream_tb_cim_s.log) |
| PASS | st_dec_ex | '101' vs 101 (data/extract.json:stream.decisions) |
| PASS | st_dec_calc | '101' vs 101 (= n('st_hops') - n('first_dec')) |
| PASS | st_chg | '24' vs '24' (hopcim/docs/WINDOW_PATH.md) |
| PASS | st_chg_ex | '24' vs 24 (data/extract.json:stream.n_all_decisions) |
| PASS | st_all | '31' vs 31 (data/extract.json:stream.n_all_hops) |
| PASS | st_frames | '149' vs 149 (data/extract.json:stream.frames) |
| PASS | st_s | '3' vs 3 (= n('st_hops') * n('hop') // n('fs')) |
| PASS | st_h | '26' vs 26 (data/extract.json:stream.wave_h) |
| PASS | p_hop_typ | '7,555' vs 7555 (= n('p_fe_frame') + n('p_dct') + n('p_net')) |
| PASS | p_hop_all | '7,651' vs 7651 (= n('p_fe_frame') + n('p_wp_all') + n('p_net')) |
| PASS | reused_frames | '48' vs 48 (= n('nfr') - 1) |
| PASS | ns_disp | '16,000' vs 16000 (= n('ns')) |
| PASS | ring_disp | '1,024' vs 1024 (= n('ring')) |
| PASS | _cfg_debug | '0x10000000' vs '0x10000000' (hopcim/xheep/patches/0002-Nexys-A7-debug-over-the-on-board-USB-BSCANE2-and-the.patch) |
| PASS | _cfg_ao | '0x20000000' vs '0x20000000' (hopcim/xheep/patches/0002-Nexys-A7-debug-over-the-on-board-USB-BSCANE2-and-the.patch) |
| PASS | _cfg_per | '0x30000000' vs '0x30000000' (hopcim/xheep/patches/0002-Nexys-A7-debug-over-the-on-board-USB-BSCANE2-and-the.patch) |
| PASS | _cfg_ext | '0xC0000000' vs '0xC0000000' (hopcim/xheep/patches/0002-Nexys-A7-debug-over-the-on-board-USB-BSCANE2-and-the.patch) |
| PASS | _cfg_ext_len | '0x40000000' vs '0x40000000' (hopcim/xheep/patches/0002-Nexys-A7-debug-over-the-on-board-USB-BSCANE2-and-the.patch) |
| PASS | _off_bootrom | '0x00010000' vs '0x00010000' (hopcim/xheep/patches/0002-Nexys-A7-debug-over-the-on-board-USB-BSCANE2-and-the.patch) |
| PASS | _off_gpio_ao | '0x00090000' vs '0x00090000' (hopcim/xheep/patches/0002-Nexys-A7-debug-over-the-on-board-USB-BSCANE2-and-the.patch) |
| PASS | _off_plic | '0x00000000' vs '0x00000000' (hopcim/xheep/patches/0002-Nexys-A7-debug-over-the-on-board-USB-BSCANE2-and-the.patch) |
| PASS | _off_gpio | '0x00020000' vs '0x00020000' (hopcim/xheep/patches/0002-Nexys-A7-debug-over-the-on-board-USB-BSCANE2-and-the.patch) |
| PASS | _off_uart | '0x00080000' vs '0x00080000' (hopcim/xheep/patches/0002-Nexys-A7-debug-over-the-on-board-USB-BSCANE2-and-the.patch) |
| PASS | _code_end | '0x00000E800' vs '0x00000E800' (hopcim/xheep/patches/0002-Nexys-A7-debug-over-the-on-board-USB-BSCANE2-and-the.patch) |
| PASS | _ram0 | '00000000' vs '00000000' (planenest/hw/x-heep/hw/core-v-mini-mcu/include/core_v_mini_mcu_pkg.sv) |
| PASS | _ram3 | '00018000' vs '00018000' (planenest/hw/x-heep/hw/core-v-mini-mcu/include/core_v_mini_mcu_pkg.sv) |
| PASS | _halt_off | '00000800' vs '00000800' (planenest/hw/x-heep/hw/core-v-mini-mcu/core_v_mini_mcu.sv) |
| PASS | a_ram | '0x0000_0000' vs '0x0000_0000' (= hx(h('_ram0'))) |
| PASS | a_ram_end | '0x0001_FFFF' vs '0x0001_FFFF' (= hx(h('_ram3') + n('ram_kib') * 1024 - 1)) |
| PASS | a_ram_end_calc | '0x0001_FFFF' vs '0x0001_FFFF' (= hx(n('ram_banks') * n('ram_kib') * 1024 - 1)) |
| PASS | a_debug | '0x1000_0000' vs '0x1000_0000' (= hx(h('_cfg_debug'))) |
| PASS | a_halt | '0x1000_0800' vs '0x1000_0800' (= hx(h('_cfg_debug') + h('_halt_off'))) |
| PASS | a_ao | '0x2000_0000' vs '0x2000_0000' (= hx(h('_cfg_ao'))) |
| PASS | a_bootrom | '0x2001_0000' vs '0x2001_0000' (= hx(h('_cfg_ao') + h('_off_bootrom'))) |
| PASS | a_gpio_ao | '0x2009_0000' vs '0x2009_0000' (= hx(h('_cfg_ao') + h('_off_gpio_ao'))) |
| PASS | a_per | '0x3000_0000' vs '0x3000_0000' (= hx(h('_cfg_per'))) |
| PASS | a_plic | '0x3000_0000' vs '0x3000_0000' (= hx(h('_cfg_per') + h('_off_plic'))) |
| PASS | a_gpio | '0x3002_0000' vs '0x3002_0000' (= hx(h('_cfg_per') + h('_off_gpio'))) |
| PASS | a_uart | '0x3008_0000' vs '0x3008_0000' (= hx(h('_cfg_per') + h('_off_uart'))) |
| PASS | a_ext | '0xC000_0000' vs '0xC000_0000' (= hx(h('_cfg_ext'))) |
| PASS | a_ext_end | '0xFFFF_FFFF' vs '0xFFFF_FFFF' (= hx(h('_cfg_ext') + h('_cfg_ext_len') - 1)) |
| PASS | a_ep | '0xC004_0000' vs '0xC004_0000' (hopcim/docs/INTEGRATION.md) |
| PASS | code_kib | '58' vs 58.0 (= h('_code_end') / 1024) |
| PASS | ram_total_kib | '128' vs 128 (= n('ram_banks') * n('ram_kib')) |
| PASS | ram_words | '8,192' vs '8192' (planenest/hw/x-heep/hw/core-v-mini-mcu/memory_subsystem.sv) |
| PASS | ram_words_calc | '8,192' vs 8192 (= n('ram_kib') * 1024 // 4) |
| PASS | xbar_m | '9' vs '9' (planenest/hw/x-heep/hw/core-v-mini-mcu/include/core_v_mini_mcu_pkg.sv) |
| PASS | xbar_s | '9' vs '9' (planenest/hw/x-heep/hw/core-v-mini-mcu/include/core_v_mini_mcu_pkg.sv) |
| PASS | osc_mhz | '100' vs '100' (hopcim/xheep/patches/0003-HopCIM-endpoint-hw-ip-hopcim-behind-FuseSoC-flags.patch) |
| PASS | mie_bit | '11' vs '11' (hopcim/sw/applications/hopcim_live/main.c) |
| PASS | mie_bit_hw | '11' vs '11' (planenest/hw/x-heep/hw/core-v-mini-mcu/cpu_subsystem.sv) |
| PASS | uart_tx_pin | 'D4' vs 'D4' (planenest/hw/x-heep/hw/fpga/xheep_fpga_support/constraints/nexys/pin_assign.xdc) |
| PASS | uart_rx_pin | 'C4' vs 'C4' (planenest/hw/x-heep/hw/fpga/xheep_fpga_support/constraints/nexys/pin_assign.xdc) |
| PASS | bscan_dtmcs | 'USER3' vs 'USER3' (hopcim/xheep/patches/0002-Nexys-A7-debug-over-the-on-board-USB-BSCANE2-and-the.patch) |
| PASS | bscan_dmi | 'USER4' vs 'USER4' (hopcim/xheep/patches/0002-Nexys-A7-debug-over-the-on-board-USB-BSCANE2-and-the.patch) |
| PASS | bit_s | 'xheep_nexys_bscan_cim128ks.bit' vs 'xheep_nexys_bscan_cim128ks.bit' (hopcim/docs/BASELINE_S.md) |
| PASS | off_msb | '17' vs '17' (hopcim/rtl/cim_endpoint.sv) |
| PASS | _bbuf_msb | '33' vs '33' (hopcim/rtl/cim_fe.sv) |
| PASS | _ribuf_msb | '41' vs '41' (hopcim/rtl/cim_fe.sv) |
| PASS | _mag_msb | '20' vs '20' (hopcim/rtl/cim_fe.sv) |
| PASS | _lmx_msb | '19' vs '19' (hopcim/rtl/cim_seq.sv) |
| PASS | bbuf_words | '512' vs '512' (hopcim/rtl/cim_fe.sv) |
| PASS | bbuf_bits | '34' vs 34 (= n('_bbuf_msb') + 1) |
| PASS | fe_bins | '128' vs '128' (hopcim/rtl/cim_fe.sv) |
| PASS | ribuf_bits | '42' vs 42 (= n('_ribuf_msb') + 1) |
| PASS | mag_bits | '21' vs 21 (= n('_mag_msb') + 1) |
| PASS | lmx_bits | '20' vs 20 (= n('_lmx_msb') + 1) |
| PASS | lr_words | '2,048' vs '2048' (hopcim/rtl/cim_seq.sv) |
| PASS | lr_used | '1,960' vs 1960 (= n('nfr') * n('nmel')) |
| PASS | feat_words | '256' vs '256' (hopcim/rtl/cim_seq.sv) |
| PASS | prm_words_s | '512' vs '512' (hopcim/rtl/cim_seq.sv) |
| PASS | act_words | '4,096' vs '4096' (hopcim/rtl/cim_seq.sv) |
| PASS | pool_half | '32' vs '32' (hopcim/rtl/cim_seq.sv) |
| PASS | pool_half_calc | '32' vs 32 (= n('map_c') // 2) |
| PASS | _seqw_msb | '31' vs '31' (hopcim/rtl/cim_audio.sv) |
| PASS | seq_word_bits | '32' vs 32 (= n('_seqw_msb') + 1) |

## B structure

| | Check | Detail |
|---|---|---|
| PASS | tiles 0..68 hold weights, 69..127 are empty | [66, 67, 68] |
| PASS | network tiles = RTL comment of cim_seq.sv (tbase 8: +0..3, +4+14l+g, +14+14l+j, +60) | 61 tiles |
| PASS | SEQUENCER.md layer table uses the same offsets |  |
| PASS | front-end tiles 0..7 = F1 F3 MEL00 MEL01 MEL11 MEL12 D1 D2 (cim_map.py) |  |
| PASS | cim_fe.sv uses front-end slots 0..5, the window path tiles 6, 7 |  |
| PASS | tile 0 (F1) holds weights in rows 0..15, columns 0..15 | {'cols': [0, 15], 'layer': 'F1', 'ncols': 16, 'nonzero': 208, 'nrows': 16, 'rows': [0, 15]} |
| PASS | tile 1 (F3) holds weights in rows 0..63, columns 0..15 | {'cols': [0, 15], 'layer': 'F3', 'ncols': 16, 'nonzero': 864, 'nrows': 64, 'rows': [0, 63]} |
| PASS | tile 6 (D1) holds weights in rows 0..39, columns 0..15 | {'cols': [0, 15], 'layer': 'D1', 'ncols': 15, 'nonzero': 592, 'nrows': 40, 'rows': [0, 39]} |
| PASS | tile 7 (D2) holds weights in rows 0..39, columns 0..3 | {'cols': [0, 3], 'layer': 'D2', 'ncols': 4, 'nonzero': 152, 'nrows': 40, 'rows': [0, 39]} |
| PASS | tile 8 (L0) holds weights in rows 0..39, columns 0..15 | {'cols': [0, 15], 'layer': 'L0', 'ncols': 16, 'nonzero': 633, 'nrows': 40, 'rows': [0, 39]} |
| PASS | tile 12 (L1) holds weights in rows 0..62, columns 0..6 | {'cols': [0, 6], 'layer': 'L1', 'ncols': 7, 'nonzero': 63, 'nrows': 63, 'rows': [0, 62]} |
| PASS | tile 21 (L1) holds weights in rows 0..56, columns 0..0 | {'cols': [0, 0], 'layer': 'L1', 'ncols': 1, 'nonzero': 9, 'nrows': 9, 'rows': [0, 56]} |
| PASS | tile 22 (L2) holds weights in rows 0..63, columns 0..15 | {'cols': [0, 15], 'layer': 'L2', 'ncols': 16, 'nonzero': 1012, 'nrows': 64, 'rows': [0, 63]} |
| PASS | tile 68 (L9) holds weights in rows 0..63, columns 0..11 | {'cols': [0, 11], 'layer': 'L9', 'ncols': 12, 'nonzero': 766, 'nrows': 64, 'rows': [0, 63]} |
| PASS | a depthwise tile is block diagonal: 63 weights, one per row (7 channels × 9 taps) | {'cols': [0, 6], 'layer': 'L1', 'ncols': 7, 'nonzero': 63, 'nrows': 63, 'rows': [0, 62]} |
| PASS | the last depthwise group (tile 21) has 1 channel: 9 weights | {'cols': [0, 0], 'layer': 'L1', 'ncols': 1, 'nonzero': 9, 'nrows': 9, 'rows': [0, 56]} |
| PASS | the 4 mel tiles cover bins 1..63 and 64..127 only | [{'cols': [0, 15], 'layer': 'MEL00', 'ncols': 16, 'nonzero': 51, 'nrows': 27, 'rows': [1, 27]}, {'cols': [0, 12], 'layer': 'MEL01', 'ncols': 13, 'nonzero': 7... |
| PASS | passes: L0 125×4, DW 125×10, PW 125×4, FC 1 (cim_seq.sv header) = 7,501 | {'L0': 500, 'L1': 1250, 'L2': 500, 'L3': 1250, 'L4': 500, 'L5': 1250, 'L6': 500, 'L7': 1250, 'L8': 500, 'L9': 1} |
| PASS | every conv/DW/PW tile runs 125 passes per inference (one per output position) |  |
| PASS | tensors: FEAT 49×10, every L0..L8 output 25×5×64, pool 64, logits 12 | {'L0_conv1': [25, 5, 64], 'L1_dw0': [25, 5, 64], 'L2_pw0': [25, 5, 64], 'L3_dw1': [25, 5, 64], 'L4_pw1': [25, 5, 64], 'L5_dw2': [25, 5, 64], 'L6_pw2': [25, 5... |
| PASS | weights: conv1 64×10×4×1, DW 1×3×3×64, PW 64×1×1×64, FC 12×64 | {'L0': [64, 10, 4, 1], 'L1': [1, 3, 3, 64], 'L2': [64, 1, 1, 64], 'L3': [1, 3, 3, 64], 'L4': [64, 1, 1, 64], 'L5': [1, 3, 3, 64], 'L6': [64, 1, 1, 64], 'L7':... |
| PASS | front-end tensors: frame 480, padded 512, 16×32 matrices, 128 bins, 40 mel, 40 lraw | {'Ai': [16, 32], 'Ar': [16, 32], 'Bi': [16, 32], 'Br': [16, 32], 'TWi': [16, 32], 'TWr': [16, 32], 'X': [16, 32], 'buf': [512], 'fr16': [480], 'im': [128], '... |
| PASS | observed pass inputs fit the widths 17/17/22/14 (4802 frames) | {'0': [-32767, 32767], '1': [-13149, 12341], '2': [0, 80755], '3': [0, 80755], '4': [0, 21732], '5': [0, 21732], '6': [-3537, 1213], '7': [-3537, 1213]} |
| PASS | network pass inputs fit 9 bits signed | [-211, 39, 0, 255] |
| PASS | conv1 gather: iy = 2 oy − 4 + fy, ix = 2 ox − 1 + fx, row 4 fy + fx |  |
| PASS | depthwise gather: row 7 (3 fy + fx) + n, iy = oy − 1 + fy |  |
| PASS | ACT word {buffer, position, c / 7}, lane c mod 7; position 5 y + x (cim_seq.sv) |  |
| PASS | FEAT: 4 byte lanes, lane b holds the columns = b mod 4 (cim_seq.sv) |  |
| PASS | engine storage: row r in lane r mod 8, columns 4q..4q+3 in bank q |  |
| PASS | X banks: row r of bank k is entry {k, r[5:3]} of lane r[2:0] |  |
| PASS | step 1 gathers x[n1] = xb[32 n1 + n2]; step 3 gathers [Br | Bi] of row k1 |  |
| PASS | cim_fe: x[15] = 0 in step 1 (the frame has 480 = 15 × 32 samples) |  |
| PASS | engine master priority: sequencer, then front-end, then CPU (cim_endpoint.sv) |  |
| PASS | a hop is 320 samples; at its end the front-end starts on frame h−1 and the network runs from hop 49 on (cim_audio.sv); HOP, NROW, NBLK = 320, 49, 50 (stream_int.py) |  |
| PASS | the 1 s window = 50 hops = 16,000 samples; its 49 frames (480 samples, one per hop) end 160 samples before it does |  |
| PASS | figure 12's stream = the RTL test vectors that tb_cim_stream passed (every hop's lmx16, all-rows flag and window maximum; every decision's class) | 150 hops, 101 decisions |
| PASS | figure 12's decision runs cover hops 49..149 without gaps and equal the per-hop classes | [[49, 74, 'go'], [75, 83, '_unknown_'], [84, 116, '_silence_'], [117, 135, '_unknown_'], [136, 147, 'off'], [148, 149, 'on']] |
| PASS | the windows of the decisions at hops 49, 99, 149 are exactly the three clips, each classified as its own label | {'149': 'on', '49': 'go', '99': '_silence_'} |
| PASS | all-rows flags: the 31 hops drawn = the flags; 24 of them at decision hops |  |
| PASS | X-HEEP files used as evidence: the 8 generated ones equal hopcim/xheep/generated.sha256 | ['planenest/hw/x-heep/hw/core-v-mini-mcu/ao_peripheral_subsystem.sv', 'planenest/hw/x-heep/hw/core-v-mini-mcu/core_v_mini_mcu.sv', 'planenest/hw/x-heep/hw/co... |
| PASS | fig 13 module host: 2 source line(s) | [] |
| PASS | fig 13 module board: 1 source line(s) | [] |
| PASS | fig 13 module usb: 2 source line(s) | [] |
| PASS | fig 13 module leds: 3 source line(s) | [] |
| PASS | fig 13 module mic: 1 source line(s) | [] |
| PASS | fig 13 module fpga: 1 source line(s) | [] |
| PASS | fig 13 module mmcm: 1 source line(s) | [] |
| PASS | fig 13 module xhs: 1 source line(s) | [] |
| PASS | fig 13 module pad: 1 source line(s) | [] |
| PASS | fig 13 module mcu: 1 source line(s) | [] |
| PASS | fig 13 module dbg: 1 source line(s) | [] |
| PASS | fig 13 module dmi: 3 source line(s) | [] |
| PASS | fig 13 module dm: 1 source line(s) | [] |
| PASS | fig 13 module cpu_ss: 1 source line(s) | [] |
| PASS | fig 13 module cpu: 1 source line(s) | [] |
| PASS | fig 13 module bus: 1 source line(s) | [] |
| PASS | fig 13 module demux: 2 source line(s) | [] |
| PASS | fig 13 module xbar: 2 source line(s) | [] |
| PASS | fig 13 module mem: 1 source line(s) | [] |
| PASS | fig 13 module ram0: 2 source line(s) | [] |
| PASS | fig 13 module ram1: 1 source line(s) | [] |
| PASS | fig 13 module ram2: 1 source line(s) | [] |
| PASS | fig 13 module ram3: 1 source line(s) | [] |
| PASS | fig 13 module ao: 1 source line(s) | [] |
| PASS | fig 13 module soc_ctrl: 1 source line(s) | [] |
| PASS | fig 13 module boot_rom: 1 source line(s) | [] |
| PASS | fig 13 module spi_ss: 1 source line(s) | [] |
| PASS | fig 13 module power: 1 source line(s) | [] |
| PASS | fig 13 module timer01: 1 source line(s) | [] |
| PASS | fig 13 module dma: 1 source line(s) | [] |
| PASS | fig 13 module fic: 1 source line(s) | [] |
| PASS | fig 13 module gpio_ao: 1 source line(s) | [] |
| PASS | fig 13 module per: 1 source line(s) | [] |
| PASS | fig 13 module plic: 1 source line(s) | [] |
| PASS | fig 13 module uart: 1 source line(s) | [] |
| PASS | fig 13 module gpio: 1 source line(s) | [] |
| PASS | fig 13 module spi_host: 1 source line(s) | [] |
| PASS | fig 13 module i2c: 1 source line(s) | [] |
| PASS | fig 13 module timer23: 1 source line(s) | [] |
| PASS | fig 13 module spi2: 1 source line(s) | [] |
| PASS | fig 13 module pdm2pcm: 1 source line(s) | [] |
| PASS | fig 13 module i2s: 1 source line(s) | [] |
| PASS | fig 13 module ep: 1 source line(s) | [] |
| PASS | fig 13 module ep_aud: 1 source line(s) | [] |
| PASS | fig 13 module ep_dec: 1 source line(s) | [] |
| PASS | fig 13 module ep_ring: 1 source line(s) | [] |
| PASS | fig 13 module ep_fe: 1 source line(s) | [] |
| PASS | fig 13 module ep_seq: 1 source line(s) | [] |
| PASS | fig 13 module ep_log2: 1 source line(s) | [] |
| PASS | fig 13 module ep_eng: 1 source line(s) | [] |
| PASS | fig 14 module obi: 2 source line(s) | [] |
| PASS | fig 14 module ring: 1 source line(s) | [] |
| PASS | fig 14 module aud: 1 source line(s) | [] |
| PASS | fig 14 module dec: 3 source line(s) | [] |
| PASS | fig 14 module hc: 1 source line(s) | [] |
| PASS | fig 14 module fe: 2 source line(s) | [] |
| PASS | fig 14 module fe_bbuf: 1 source line(s) | [] |
| PASS | fig 14 module fe_ribuf: 1 source line(s) | [] |
| PASS | fig 14 module fe_mag: 1 source line(s) | [] |
| PASS | fig 14 module fe_mel: 1 source line(s) | [] |
| PASS | fig 14 module fe_lraw: 2 source line(s) | [] |
| PASS | fig 14 module wp: 1 source line(s) | [] |
| PASS | fig 14 module wp_lr: 1 source line(s) | [] |
| PASS | fig 14 module wp_bm: 1 source line(s) | [] |
| PASS | fig 14 module wp_log2: 1 source line(s) | [] |
| PASS | fig 14 module seq: 1 source line(s) | [] |
| PASS | fig 14 module feat: 2 source line(s) | [] |
| PASS | fig 14 module gather: 1 source line(s) | [] |
| PASS | fig 14 module rq: 1 source line(s) | [] |
| PASS | fig 14 module prm: 1 source line(s) | [] |
| PASS | fig 14 module act: 1 source line(s) | [] |
| PASS | fig 14 module pool: 1 source line(s) | [] |
| PASS | fig 14 module logit: 2 source line(s) | [] |
| PASS | fig 14 module eng: 1 source line(s) | [] |
| **FAIL** | fig 14 module emux: 1 source line(s) | ['hopcim/rtl/cim_endpoint.sv: \\.start_i  \\(seq_busy \\? seq_pass : \\(fe_owns \\? fe_pass : \\'] |
| PASS | fig 14 module xrf: 2 source line(s) | [] |
| PASS | fig 14 module wmem: 1 source line(s) | [] |
| PASS | fig 14 module mac: 2 source line(s) | [] |
| PASS | fig 13 connection i_cpu_bus: 2 source line(s) | [] |
| PASS | fig 13 connection i_bus_ram: 2 source line(s) | [] |
| PASS | fig 13 connection i_bus_rom: 2 source line(s) | [] |
| PASS | fig 13 connection i_bus_dm: 3 source line(s) | [] |
| PASS | fig 13 connection d_cpu_bus: 2 source line(s) | [] |
| PASS | fig 13 connection d_bus_ram: 1 source line(s) | [] |
| PASS | fig 13 connection d_bus_ao: 1 source line(s) | [] |
| PASS | fig 13 connection d_bus_per: 1 source line(s) | [] |
| PASS | fig 13 connection d_ext_ep: 5 source line(s) | [] |
| PASS | fig 13 connection g_host_usb: 2 source line(s) | [] |
| PASS | fig 13 connection g_usb_dmi: 3 source line(s) | [] |
| PASS | fig 13 connection g_dmi_dm: 2 source line(s) | [] |
| PASS | fig 13 connection g_dm_cpu: 4 source line(s) | [] |
| PASS | fig 13 connection q_ep_plic: 4 source line(s) | [] |
| PASS | fig 13 connection q_plic_cpu: 4 source line(s) | [] |
| PASS | fig 13 connection a_mic_pad: 1 source line(s) | [] |
| PASS | fig 13 connection a_pad_ep: 3 source line(s) | [] |
| PASS | fig 13 connection a_ep_pad: 3 source line(s) | [] |
| PASS | fig 13 connection a_pad_mic: 1 source line(s) | [] |
| PASS | fig 13 connection o_uart_pad: 1 source line(s) | [] |
| PASS | fig 13 connection o_pad_usb: 1 source line(s) | [] |
| PASS | fig 13 connection o_gpio_pad: 2 source line(s) | [] |
| PASS | fig 13 connection o_pad_leds: 1 source line(s) | [] |
| PASS | fig 14 connection x_pins_dec: 2 source line(s) | [] |
| PASS | fig 14 connection x_dec_pins: 2 source line(s) | [] |
| PASS | fig 14 connection x_dec_ring: 2 source line(s) | [] |
| PASS | fig 14 connection x_dec_hc: 2 source line(s) | [] |
| PASS | fig 14 connection x_ring_fe: 2 source line(s) | [] |
| PASS | fig 14 connection x_hc_fe: 2 source line(s) | [] |
| PASS | fig 14 connection x_fe_hc: 1 source line(s) | [] |
| PASS | fig 14 connection x_hc_seq: 2 source line(s) | [] |
| PASS | fig 14 connection x_seq_hc: 2 source line(s) | [] |
| PASS | fig 14 connection x_hc_bm: 2 source line(s) | [] |
| PASS | fig 14 connection x_fe_x1: 2 source line(s) | [] |
| PASS | fig 14 connection x_fe_go: 1 source line(s) | [] |
| **FAIL** | fig 14 connection x_seq_go: 2 source line(s) | ['hopcim/rtl/cim_seq.sv: assign go_o    = wp_on \\? wp_go : issue;'] |
| **FAIL** | fig 14 connection x_emux_eng: 1 source line(s) | ['hopcim/rtl/cim_endpoint.sv: \\.tile_i   \\(seq_busy \\? seq_tile : \\(fe_owns \\? fe_tile : o'] |
| **FAIL** | fig 14 connection x_gather_x2: 3 source line(s) | ['hopcim/rtl/cim_endpoint.sv: \\.xw_data_i\\(seq_xw_data\\),'] |
| **FAIL** | fig 14 connection x_wp_x2: 2 source line(s) | ['hopcim/rtl/cim_seq.sv: assign xw_we_o   = wp_on \\? ld_v : g2_v;'] |
| PASS | fig 14 connection x_xrf_mac: 1 source line(s) | [] |
| PASS | fig 14 connection x_wmem_mac: 1 source line(s) | [] |
| PASS | fig 14 connection x_res_fe: 2 source line(s) | [] |
| PASS | fig 14 connection x_res_seq: 1 source line(s) | [] |
| PASS | fig 14 connection x_res_wp: 1 source line(s) | [] |
| PASS | fig 14 connection x_fe_lraw: 3 source line(s) | [] |
| PASS | fig 14 connection x_log2: 1 source line(s) | [] |
| PASS | fig 14 connection x_wp_feat: 2 source line(s) | [] |
| PASS | fig 14 connection x_feat_gather: 1 source line(s) | [] |
| PASS | fig 14 connection x_act_gather: 1 source line(s) | [] |
| PASS | fig 14 connection x_pool_gather: 1 source line(s) | [] |
| PASS | fig 14 connection x_prm_rq: 2 source line(s) | [] |
| PASS | fig 14 connection x_rq_act: 1 source line(s) | [] |
| PASS | fig 14 connection x_rq_pool: 1 source line(s) | [] |
| PASS | fig 14 connection x_rq_logit: 1 source line(s) | [] |
| PASS | fig 14 connection x_irq: 2 source line(s) | [] |
| PASS | fig 14 connection c_aud: 2 source line(s) | [] |
| PASS | fig 14 connection c_ring: 2 source line(s) | [] |
| PASS | fig 14 connection c_lraw: 1 source line(s) | [] |
| PASS | fig 14 connection c_x: 1 source line(s) | [] |
| PASS | fig 14 connection c_w: 2 source line(s) | [] |
| PASS | fig 14 connection c_res: 1 source line(s) | [] |
| PASS | fig 14 connection c_feat: 2 source line(s) | [] |
| PASS | fig 14 connection c_prm: 1 source line(s) | [] |
| PASS | fig 14 connection c_act: 1 source line(s) | [] |
| PASS | fig 14 connection c_logit: 1 source line(s) | [] |
| PASS | fig 13 module usb sits in board |  |
| PASS | fig 13 module leds sits in board |  |
| PASS | fig 13 module mic sits in board |  |
| PASS | fig 13 module fpga sits in board |  |
| PASS | fig 13 module mmcm sits in fpga |  |
| PASS | fig 13 module xhs sits in fpga |  |
| PASS | fig 13 module pad sits in xhs |  |
| PASS | fig 13 module mcu sits in xhs |  |
| PASS | fig 13 module dbg sits in mcu |  |
| PASS | fig 13 module dmi sits in dbg |  |
| PASS | fig 13 module dm sits in dbg |  |
| PASS | fig 13 module cpu_ss sits in mcu |  |
| PASS | fig 13 module cpu sits in cpu_ss |  |
| PASS | fig 13 module bus sits in mcu |  |
| PASS | fig 13 module demux sits in bus |  |
| PASS | fig 13 module xbar sits in bus |  |
| PASS | fig 13 module mem sits in mcu |  |
| PASS | fig 13 module ram0 sits in mem |  |
| PASS | fig 13 module ram1 sits in mem |  |
| PASS | fig 13 module ram2 sits in mem |  |
| PASS | fig 13 module ram3 sits in mem |  |
| PASS | fig 13 module ao sits in mcu |  |
| PASS | fig 13 module soc_ctrl sits in ao |  |
| PASS | fig 13 module boot_rom sits in ao |  |
| PASS | fig 13 module spi_ss sits in ao |  |
| PASS | fig 13 module power sits in ao |  |
| PASS | fig 13 module timer01 sits in ao |  |
| PASS | fig 13 module dma sits in ao |  |
| PASS | fig 13 module fic sits in ao |  |
| PASS | fig 13 module gpio_ao sits in ao |  |
| PASS | fig 13 module per sits in mcu |  |
| PASS | fig 13 module plic sits in per |  |
| PASS | fig 13 module uart sits in per |  |
| PASS | fig 13 module gpio sits in per |  |
| PASS | fig 13 module spi_host sits in per |  |
| PASS | fig 13 module i2c sits in per |  |
| PASS | fig 13 module timer23 sits in per |  |
| PASS | fig 13 module spi2 sits in per |  |
| PASS | fig 13 module pdm2pcm sits in per |  |
| PASS | fig 13 module i2s sits in per |  |
| PASS | fig 13 module ep sits in fpga |  |
| PASS | fig 13 module ep_aud sits in ep |  |
| PASS | fig 13 module ep_dec sits in ep_aud |  |
| PASS | fig 13 module ep_ring sits in ep |  |
| PASS | fig 13 module ep_fe sits in ep |  |
| PASS | fig 13 module ep_seq sits in ep |  |
| PASS | fig 13 module ep_log2 sits in ep_seq |  |
| PASS | fig 13 module ep_eng sits in ep |  |
| PASS | fig 14 module dec sits in aud |  |
| PASS | fig 14 module hc sits in aud |  |
| PASS | fig 14 module fe_bbuf sits in fe |  |
| PASS | fig 14 module fe_ribuf sits in fe |  |
| PASS | fig 14 module fe_mag sits in fe |  |
| PASS | fig 14 module fe_mel sits in fe |  |
| PASS | fig 14 module fe_lraw sits in fe |  |
| PASS | fig 14 module wp sits in seq |  |
| PASS | fig 14 module wp_lr sits in wp |  |
| PASS | fig 14 module wp_bm sits in wp |  |
| PASS | fig 14 module wp_log2 sits in wp |  |
| PASS | fig 14 module feat sits in seq |  |
| PASS | fig 14 module gather sits in seq |  |
| PASS | fig 14 module rq sits in seq |  |
| PASS | fig 14 module prm sits in seq |  |
| PASS | fig 14 module act sits in seq |  |
| PASS | fig 14 module pool sits in seq |  |
| PASS | fig 14 module logit sits in seq |  |
| PASS | fig 14 module emux sits in eng |  |
| PASS | fig 14 module xrf sits in eng |  |
| PASS | fig 14 module wmem sits in eng |  |
| PASS | fig 14 module mac sits in eng |  |
| PASS | every connection joins registered modules |  |
| PASS | figure 13 draws exactly the 73 registered modules and connections | not drawn: [], unregistered: [] |
| PASS | figure 14 draws exactly the 70 registered modules and connections | not drawn: [], unregistered: [] |

## C figures

| | Check | Detail |
|---|---|---|
| PASS | 01_system_architecture: svg, pdf, png present and from this build |  |
| PASS | 01_system_architecture: every printed number is a verified fact or a declared structural number (86 numbers) |  |
| PASS | 02_hop_operation: svg, pdf, png present and from this build |  |
| PASS | 02_hop_operation: every printed number is a verified fact or a declared structural number (81 numbers) |  |
| PASS | 03_pipeline: svg, pdf, png present and from this build |  |
| PASS | 03_pipeline: every printed number is a verified fact or a declared structural number (102 numbers) |  |
| PASS | 04_dataflow_frontend: svg, pdf, png present and from this build |  |
| PASS | 04_dataflow_frontend: every printed number is a verified fact or a declared structural number (191 numbers) |  |
| PASS | 05_dataflow_windowpath: svg, pdf, png present and from this build |  |
| PASS | 05_dataflow_windowpath: every printed number is a verified fact or a declared structural number (107 numbers) |  |
| PASS | 06_dataflow_network: svg, pdf, png present and from this build |  |
| PASS | 06_dataflow_network: every printed number is a verified fact or a declared structural number (213 numbers) |  |
| PASS | 07_tile_map: svg, pdf, png present and from this build |  |
| PASS | 07_tile_map: every printed number is a verified fact or a declared structural number (215 numbers) |  |
| PASS | 08_tile_layouts: svg, pdf, png present and from this build |  |
| PASS | 08_tile_layouts: every printed number is a verified fact or a declared structural number (166 numbers) |  |
| PASS | 09_pass_gather: svg, pdf, png present and from this build |  |
| PASS | 09_pass_gather: every printed number is a verified fact or a declared structural number (183 numbers) |  |
| PASS | 10_memory_layouts: svg, pdf, png present and from this build |  |
| PASS | 10_memory_layouts: every printed number is a verified fact or a declared structural number (115 numbers) |  |
| PASS | 11_engine_and_sequencer: svg, pdf, png present and from this build |  |
| PASS | 11_engine_and_sequencer: every printed number is a verified fact or a declared structural number (47 numbers) |  |
| PASS | 12_what_is_a_hop: svg, pdf, png present and from this build |  |
| PASS | 12_what_is_a_hop: every printed number is a verified fact or a declared structural number (118 numbers) |  |
| PASS | 13_module_layout: svg, pdf, png present and from this build |  |
| PASS | 13_module_layout: every printed number is a verified fact or a declared structural number (71 numbers) |  |
| PASS | 13_module_layout: every printed address is a verified fact (11 addresses) |  |
| PASS | 14_endpoint_datapath: svg, pdf, png present and from this build |  |
| PASS | 14_endpoint_datapath: every printed number is a verified fact or a declared structural number (120 numbers) |  |
| PASS | 14_endpoint_datapath: every printed address is a verified fact (9 addresses) |  |

**629 of 634 checks pass.**

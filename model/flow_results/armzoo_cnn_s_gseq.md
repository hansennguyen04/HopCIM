# armzoo_cnn_s_gseq: HopCIM flow report

Model `cnn_s_quantized.tflite`; operators CONV_2D, FULLY_CONNECTED, RESHAPE, SOFTMAX.

**Exact:** 2 inputs (random and extremes): every operator's output equal to TFLite's reference kernels: **yes** (class differs on 0).

| Layer | Out | acc bits (int32 / engine 48) | DWU products (20-bit) | multiplier range | shifts | activation |
|---|---|---|---|---|---|---|
| CONV_2D | [1, 40, 7, 28] | 21 (ok / ok) | – | 1081607902..2132833293 | -10..-6 | RELU |
| CONV_2D | [1, 16, 4, 30] | 25 (ok / ok) | – | 1077658174..2075966212 | -7..-6 | RELU |
| FULLY_CONNECTED | [1, 16] | 24 (ok / ok) | – | 1331195725..1331195725 | -8..-8 | NONE |
| FULLY_CONNECTED | [1, 128] | 18 (ok / ok) | – | 1937167208..1937167208 | -6..-6 | RELU |
| FULLY_CONNECTED | [1, 12] | 22 (ok / ok) | – | 1201210766..1201210766 | -10..-10 | NONE |

| Layer | Engine | Tiles | Passes | Cycles [prediction] | Rule |
|---|---|---:|---:|---:|---|
| CONV_2D [1, 40, 7, 28] | CIM (general convolution mode) | 2 | 560 | 22446 | pass loop (280 positions, words 40 per row tile, C 2) + 10 |
| CONV_2D [1, 16, 4, 30] | CIM (general convolution mode) | 40 | 2560 | 23076 | pass loop (64 positions, words 8 per row tile, C 2) + 1 |
| FULLY_CONNECTED [1, 16] | CIM (dense mode) | 32 | 32 | 324 | pass loop (1 positions, words 8 per row tile, C 1) + 1 |
| FULLY_CONNECTED [1, 128] | CIM (dense mode) | 8 | 8 | 102 | pass loop (1 positions, words 2 per row tile, C 8) + 1 |
| FULLY_CONNECTED [1, 12] | CIM (dense mode) | 2 | 2 | 54 | pass loop (1 positions, words 8 per row tile, C 1) + 1 |

Sequencer `cim_gseq`, rule `net5`. Tiles: **84** (largest layer 40); fits the 128-tile board build: True; operators supported: True.
Network cycles [prediction], go to done: **46002**; passes 3162.
Energy: no energy model for cim_gseq (the unit costs are calibrated on cim_seq only).

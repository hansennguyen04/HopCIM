# armzoo_dnn_s_gseq: HopCIM flow report

Model `dnn_s_quantized.tflite`; operators FULLY_CONNECTED, SOFTMAX.

**Exact:** 52 inputs (random and extremes): every operator's output equal to TFLite's reference kernels: **yes** (class differs on 0).

| Layer | Out | acc bits (int32 / engine 48) | DWU products (20-bit) | multiplier range | shifts | activation |
|---|---|---|---|---|---|---|
| FULLY_CONNECTED | [1, 144] | 22 (ok / ok) | – | 1901577989..1901577989 | -6..-6 | RELU |
| FULLY_CONNECTED | [1, 144] | 22 (ok / ok) | – | 1857097977..1857097977 | -8..-8 | RELU |
| FULLY_CONNECTED | [1, 144] | 22 (ok / ok) | – | 1143565917..1143565917 | -6..-6 | RELU |
| FULLY_CONNECTED | [1, 12] | 22 (ok / ok) | – | 1374243659..1374243659 | -9..-9 | NONE |

| Layer | Engine | Tiles | Passes | Cycles [prediction] | Rule |
|---|---|---:|---:|---:|---|
| FULLY_CONNECTED [1, 144] | CIM (dense mode) | 36 | 36 | 369 | pass loop (1 positions, words 8 per row tile, C 9) + 10 |
| FULLY_CONNECTED [1, 144] | CIM (dense mode) | 27 | 27 | 279 | pass loop (1 positions, words 8 per row tile, C 9) + 1 |
| FULLY_CONNECTED [1, 144] | CIM (dense mode) | 27 | 27 | 279 | pass loop (1 positions, words 8 per row tile, C 9) + 1 |
| FULLY_CONNECTED [1, 12] | CIM (dense mode) | 3 | 3 | 63 | pass loop (1 positions, words 8 per row tile, C 1) + 1 |

Sequencer `cim_gseq`, rule as frozen at `net4`. Tiles: **93** (largest layer 36); fits the 128-tile board build: True; operators supported: True.
Network cycles [prediction], go to done: **990**; passes 93.
Energy: no energy model for cim_gseq (the unit costs are calibrated on cim_seq only).

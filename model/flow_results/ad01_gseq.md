# ad01_gseq: HopCIM flow report

Model `ad01_int8.tflite`; operators FULLY_CONNECTED.

**Exact:** 52 inputs (random and extremes): every operator's output equal to TFLite's reference kernels: **yes** (class differs on 0).

| Layer | Out | acc bits (int32 / engine 48) | DWU products (20-bit) | multiplier range | shifts | activation |
|---|---|---|---|---|---|---|
| FULLY_CONNECTED | [1, 128] | 23 (ok / ok) | – | 1638001719..1638001719 | -8..-8 | RELU |
| FULLY_CONNECTED | [1, 128] | 20 (ok / ok) | – | 1442659867..1442659867 | -5..-5 | RELU |
| FULLY_CONNECTED | [1, 128] | 19 (ok / ok) | – | 1185020333..1185020333 | -2..-2 | RELU |
| FULLY_CONNECTED | [1, 128] | 19 (ok / ok) | – | 1439819856..1439819856 | -4..-4 | RELU |
| FULLY_CONNECTED | [1, 8] | 20 (ok / ok) | – | 1085889731..1085889731 | -6..-6 | RELU |
| FULLY_CONNECTED | [1, 128] | 18 (ok / ok) | – | 1442237646..1442237646 | -5..-5 | RELU |
| FULLY_CONNECTED | [1, 128] | 20 (ok / ok) | – | 1315670656..1315670656 | -5..-5 | RELU |
| FULLY_CONNECTED | [1, 128] | 20 (ok / ok) | – | 1994356874..1994356874 | -6..-6 | RELU |
| FULLY_CONNECTED | [1, 128] | 21 (ok / ok) | – | 1105921578..1105921578 | -6..-6 | RELU |
| FULLY_CONNECTED | [1, 640] | 22 (ok / ok) | – | 1462485049..1462485049 | -9..-9 | NONE |

| Layer | Engine | Tiles | Passes | Cycles [prediction] | Rule |
|---|---|---:|---:|---:|---|
| FULLY_CONNECTED [1, 128] | CIM (dense mode) | 80 | 80 | 765 | pass loop (1 positions, words 8 per row tile, C 8) + 10 |
| FULLY_CONNECTED [1, 128] | CIM (dense mode) | 16 | 16 | 180 | pass loop (1 positions, words 8 per row tile, C 8) + 1 |
| FULLY_CONNECTED [1, 128] | CIM (dense mode) | 16 | 16 | 180 | pass loop (1 positions, words 8 per row tile, C 8) + 1 |
| FULLY_CONNECTED [1, 128] | CIM (dense mode) | 16 | 16 | 180 | pass loop (1 positions, words 8 per row tile, C 8) + 1 |
| FULLY_CONNECTED [1, 8] | CIM (dense mode) | 2 | 2 | 54 | pass loop (1 positions, words 8 per row tile, C 1) + 1 |
| FULLY_CONNECTED [1, 128] | CIM (dense mode) | 8 | 8 | 101 | pass loop (1 positions, words 1 per row tile, C 8) + 1 |
| FULLY_CONNECTED [1, 128] | CIM (dense mode) | 16 | 16 | 180 | pass loop (1 positions, words 8 per row tile, C 8) + 1 |
| FULLY_CONNECTED [1, 128] | CIM (dense mode) | 16 | 16 | 180 | pass loop (1 positions, words 8 per row tile, C 8) + 1 |
| FULLY_CONNECTED [1, 128] | CIM (dense mode) | 16 | 16 | 180 | pass loop (1 positions, words 8 per row tile, C 8) + 1 |
| FULLY_CONNECTED [1, 640] | CIM (dense mode) | 80 | 80 | 756 | pass loop (1 positions, words 8 per row tile, C 40) + 1 |

Sequencer `cim_gseq`, rule as frozen at `cfd1a4b`. Tiles: **266** (largest layer 80); fits the 128-tile board build: False; operators supported: True.
Network cycles [prediction], go to done: **2756**; passes 266.
Energy: no energy model for cim_gseq (the unit costs are calibrated on cim_seq only).

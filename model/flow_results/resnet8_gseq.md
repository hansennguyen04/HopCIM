# resnet8_gseq: HopCIM flow report

Model `pretrainedResnet_quant.tflite`; operators ADD, AVERAGE_POOL_2D, CONV_2D, FULLY_CONNECTED, RESHAPE, SOFTMAX.

**Exact:** 232 inputs (random and extremes, 200 CIFAR-10 test images): every operator's output equal to TFLite's reference kernels: **yes** (class differs on 0).

| Layer | Out | acc bits (int32 / engine 48) | DWU products (20-bit) | multiplier range | shifts | activation |
|---|---|---|---|---|---|---|
| CONV_2D | [1, 32, 32, 16] | 20 (ok / ok) | – | 1101019486..2105523684 | -11..-7 | RELU |
| CONV_2D | [1, 32, 32, 16] | 22 (ok / ok) | – | 1080680068..2119972472 | -9..-7 | RELU |
| CONV_2D | [1, 32, 32, 16] | 22 (ok / ok) | – | 1090201673..2064353696 | -10..-8 | NONE |
| CONV_2D | [1, 16, 16, 32] | 22 (ok / ok) | – | 1164799555..2118754499 | -9..-8 | RELU |
| CONV_2D | [1, 16, 16, 32] | 23 (ok / ok) | – | 1123517849..1959213353 | -10..-8 | NONE |
| CONV_2D | [1, 16, 16, 32] | 20 (ok / ok) | – | 1098714636..2098027133 | -9..-7 | NONE |
| CONV_2D | [1, 8, 8, 64] | 23 (ok / ok) | – | 1128884416..2090751654 | -9..-8 | RELU |
| CONV_2D | [1, 8, 8, 64] | 24 (ok / ok) | – | 1125906191..2125023802 | -10..-9 | NONE |
| CONV_2D | [1, 8, 8, 64] | 21 (ok / ok) | – | 1076510205..2143168091 | -10..-8 | NONE |
| FULLY_CONNECTED | [1, 10] | 21 (ok / ok) | – | 1552512760..1552512760 | -5..-5 | NONE |

| Layer | Engine | Tiles | Passes | Cycles [prediction] | Rule |
|---|---|---:|---:|---:|---|
| CONV_2D [1, 32, 32, 16] | CIM | 1 | 1024 | 9262 | pass loop (1024 positions, words 9 per row tile, C 1) + 10 |
| CONV_2D [1, 32, 32, 16] | CIM | 3 | 3072 | 27684 | pass loop (1024 positions, words 2..8 per row tile, C 1) + 1 |
| CONV_2D [1, 32, 32, 16] | CIM | 3 | 3072 | 27684 | pass loop (1024 positions, words 2..8 per row tile, C 1) + 1 |
| ADD [1, 32, 32, 16] | adder | 0 | 0 | 8208 | elements / 2 + 12 + 4 |
| CONV_2D [1, 16, 16, 32] | CIM | 6 | 1536 | 13860 | pass loop (256 positions, words 2..8 per row tile, C 2) + 1 |
| CONV_2D [1, 16, 16, 32] | CIM | 10 | 2560 | 23076 | pass loop (256 positions, words 4..8 per row tile, C 2) + 1 |
| CONV_2D [1, 16, 16, 32] | CIM | 2 | 512 | 4638 | pass loop (256 positions, words 2 per row tile, C 2) + 1 |
| ADD [1, 16, 16, 32] | adder | 0 | 0 | 4112 | elements / 2 + 12 + 4 |
| CONV_2D [1, 8, 8, 64] | CIM | 20 | 1280 | 11556 | pass loop (64 positions, words 4..8 per row tile, C 4) + 1 |
| CONV_2D [1, 8, 8, 64] | CIM | 36 | 2304 | 20772 | pass loop (64 positions, words 8 per row tile, C 4) + 1 |
| CONV_2D [1, 8, 8, 64] | CIM | 4 | 256 | 2336 | pass loop (64 positions, words 4 per row tile, C 4) + 1 |
| ADD [1, 8, 8, 64] | adder | 0 | 0 | 2064 | elements / 2 + 12 + 4 |
| AVERAGE_POOL_2D [1, 1, 1, 64] | pool | 0 | 0 | 526 | input words + 10 + 4 |
| FULLY_CONNECTED [1, 10] | CIM (dense mode) | 1 | 1 | 45 | pass loop (1 positions, words 8 per row tile, C 1) + 1 |

Sequencer `cim_gseq`, rule as frozen at `cfd1a4b`. Tiles: **86** (largest layer 36); fits the 128-tile board build: True; operators supported: True.
Network cycles [prediction], go to done: **155823**; passes 15617.
Energy: no energy model for cim_gseq (the unit costs are calibrated on cim_seq only).

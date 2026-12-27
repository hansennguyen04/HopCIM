# resnet8: HopCIM flow report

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
| CONV_2D [1, 32, 32, 16] | CIM | 1 | 1024 | 9249 | passes x 9 + 33 |
| CONV_2D [1, 32, 32, 16] | CIM | 3 | 3072 | 27679 | passes x 9 + 31 |
| CONV_2D [1, 32, 32, 16] | CIM | 3 | 3072 | 27679 | passes x 9 + 31 |
| ADD [1, 32, 32, 16] | unsupported by cim_seq (cim_gseq has it) | 0 | 0 | None |  |
| CONV_2D [1, 16, 16, 32] | CIM | 6 | 1536 | 13855 | passes x 9 + 31 |
| CONV_2D [1, 16, 16, 32] | CIM | 10 | 2560 | 23071 | passes x 9 + 31 |
| CONV_2D [1, 16, 16, 32] | CIM | 2 | 512 | 4639 | passes x 9 + 31 |
| ADD [1, 16, 16, 32] | unsupported by cim_seq (cim_gseq has it) | 0 | 0 | None |  |
| CONV_2D [1, 8, 8, 64] | CIM | 20 | 1280 | 11551 | passes x 9 + 31 |
| CONV_2D [1, 8, 8, 64] | CIM | 36 | 2304 | 20767 | passes x 9 + 31 |
| CONV_2D [1, 8, 8, 64] | CIM | 4 | 256 | 2335 | passes x 9 + 31 |
| ADD [1, 8, 8, 64] | unsupported by cim_seq (cim_gseq has it) | 0 | 0 | None |  |
| AVERAGE_POOL_2D [1, 1, 1, 64] | fused into the previous layer's requantisation | 0 | 0 | 0 |  |
| FULLY_CONNECTED [1, 10] | CIM | 1 | 1 | 92 | passes x 9 + 83 |

Tiles: network 86 + front-end 8 = **94** (6 macros of 16); largest layer 36; activation tensor up to 3072 words (two buffers of 1,250 today).
Fits today's hardware: tiles True, activation memory False, depthwise unit's 3x3 stride-1 layers True, operators False.
Network cycles [prediction]: **None**; worst hop None; lowest real-time clock None MHz.
Energy: not predicted (unsupported operator)


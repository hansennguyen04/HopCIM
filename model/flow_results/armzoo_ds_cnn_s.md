# armzoo_ds_cnn_s: HopCIM flow report

Model `ds_cnn_s_quantized.tflite`; operators AVERAGE_POOL_2D, CONV_2D, DEPTHWISE_CONV_2D, FULLY_CONNECTED, RESHAPE, SOFTMAX.

**Exact:** 152 inputs (random and extremes, 100 GSC test clips through HopCIM's integer MFCC (MLPerf's front-end)): every operator's output equal to TFLite's reference kernels: **yes** (class differs on 0).

| Layer | Out | acc bits (int32 / engine 48) | DWU products (20-bit) | multiplier range | shifts | activation |
|---|---|---|---|---|---|---|
| CONV_2D | [1, 25, 5, 64] | 21 (ok / ok) | – | 1092364031..2133834764 | -9..-6 | RELU |
| DEPTHWISE_CONV_2D | [1, 25, 5, 64] | 19 (ok / ok) | 19 ok | 1075050400..2110250137 | -8..-5 | RELU |
| CONV_2D | [1, 25, 5, 64] | 21 (ok / ok) | – | 1082275461..2135007966 | -8..-7 | RELU |
| DEPTHWISE_CONV_2D | [1, 25, 5, 64] | 19 (ok / ok) | 19 ok | 1101940259..2136205496 | -8..-5 | RELU |
| CONV_2D | [1, 25, 5, 64] | 21 (ok / ok) | – | 1076596557..2146008682 | -7..-6 | RELU |
| DEPTHWISE_CONV_2D | [1, 25, 5, 64] | 19 (ok / ok) | 19 ok | 1091382538..2131977275 | -8..-6 | RELU |
| CONV_2D | [1, 25, 5, 64] | 21 (ok / ok) | – | 1085767881..2138879304 | -9..-7 | RELU |
| DEPTHWISE_CONV_2D | [1, 25, 5, 64] | 19 (ok / ok) | 19 ok | 1088714460..2116718699 | -7..-4 | RELU |
| CONV_2D | [1, 25, 5, 64] | 22 (ok / ok) | – | 1094227451..1990535881 | -8..-6 | RELU |
| FULLY_CONNECTED | [1, 12] | 22 (ok / ok) | – | 1551937734..1551937734 | -8..-8 | NONE |

| Layer | Engine | Tiles | Passes | Cycles [prediction] | Rule |
|---|---|---:|---:|---:|---|
| CONV_2D [1, 25, 5, 64] | CIM | 4 | 500 | 4533 | passes x 9 + 33 |
| DEPTHWISE_CONV_2D [1, 25, 5, 64] | DWU | 0 | 0 | 11260 | 10 groups x 125 positions x 9 chunks + 10 |
| CONV_2D [1, 25, 5, 64] | CIM | 4 | 500 | 4531 | passes x 9 + 31 |
| DEPTHWISE_CONV_2D [1, 25, 5, 64] | DWU | 0 | 0 | 11260 | 10 groups x 125 positions x 9 chunks + 10 |
| CONV_2D [1, 25, 5, 64] | CIM | 4 | 500 | 4531 | passes x 9 + 31 |
| DEPTHWISE_CONV_2D [1, 25, 5, 64] | DWU | 0 | 0 | 11260 | 10 groups x 125 positions x 9 chunks + 10 |
| CONV_2D [1, 25, 5, 64] | CIM | 4 | 500 | 4531 | passes x 9 + 31 |
| DEPTHWISE_CONV_2D [1, 25, 5, 64] | DWU | 0 | 0 | 11260 | 10 groups x 125 positions x 9 chunks + 10 |
| CONV_2D [1, 25, 5, 64] | CIM | 4 | 500 | 4531 | passes x 9 + 31 |
| AVERAGE_POOL_2D [1, 1, 1, 64] | fused into the previous layer's requantisation | 0 | 0 | 0 |  |
| FULLY_CONNECTED [1, 12] | CIM | 1 | 1 | 92 | passes x 9 + 83 |

Tiles: network 21 + front-end 8 = **29** (2 macros of 16); largest layer 4; activation tensor up to 1250 words (two buffers of 1,250 today).
Fits today's hardware: tiles True, activation memory True, depthwise unit's 3x3 stride-1 layers True, operators True.
Network cycles [prediction]: **67789**; worst hop 80020; lowest real-time clock 4.096 MHz.
Energy per inference [E]: **1013.2 nJ**
; power [E] at 20 ms / 40 ms / U: 75.80 / 50.29 / 27.96 uW

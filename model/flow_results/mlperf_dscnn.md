# mlperf_dscnn: HopCIM flow report

Model `kws_ref_model.tflite`; operators AVERAGE_POOL_2D, CONV_2D, DEPTHWISE_CONV_2D, FULLY_CONNECTED, RESHAPE, SOFTMAX.

**Exact:** 252 inputs (random and extremes, 200 GSC test clips through HopCIM's integer MFCC (MLPerf's front-end)): every operator's output equal to TFLite's reference kernels: **yes** (class differs on 0).

| Layer | Out | acc bits (int32 / engine 48) | DWU products (20-bit) | multiplier range | shifts | activation |
|---|---|---|---|---|---|---|
| CONV_2D | [1, 25, 5, 64] | 21 (ok / ok) | – | 1075542397..2147314432 | -8..-6 | RELU |
| DEPTHWISE_CONV_2D | [1, 25, 5, 64] | 19 (ok / ok) | 19 ok | 1078765408..2142376177 | -7..-5 | RELU |
| CONV_2D | [1, 25, 5, 64] | 21 (ok / ok) | – | 1074189536..2135868985 | -8..-7 | RELU |
| DEPTHWISE_CONV_2D | [1, 25, 5, 64] | 19 (ok / ok) | 19 ok | 1080317016..2122974424 | -7..-5 | RELU |
| CONV_2D | [1, 25, 5, 64] | 21 (ok / ok) | – | 1084564680..2134661778 | -8..-6 | RELU |
| DEPTHWISE_CONV_2D | [1, 25, 5, 64] | 19 (ok / ok) | 19 ok | 1082442094..2137666356 | -8..-6 | RELU |
| CONV_2D | [1, 25, 5, 64] | 21 (ok / ok) | – | 1075221221..2145988373 | -8..-7 | RELU |
| DEPTHWISE_CONV_2D | [1, 25, 5, 64] | 19 (ok / ok) | 19 ok | 1078342080..2145427927 | -9..-6 | RELU |
| CONV_2D | [1, 25, 5, 64] | 21 (ok / ok) | – | 1128270331..2132778438 | -8..-7 | RELU |
| FULLY_CONNECTED | [1, 12] | 21 (ok / ok) | – | 1278221421..1278221421 | -7..-7 | NONE |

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

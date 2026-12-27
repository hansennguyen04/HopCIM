# armzoo_ds_cnn_m: HopCIM flow report

Model `ds_cnn_m_quantized.tflite`; operators AVERAGE_POOL_2D, CONV_2D, DEPTHWISE_CONV_2D, FULLY_CONNECTED, RESHAPE, SOFTMAX.

**Exact:** 152 inputs (random and extremes, 100 GSC test clips through HopCIM's integer MFCC (MLPerf's front-end)): every operator's output equal to TFLite's reference kernels: **yes** (class differs on 0).

| Layer | Out | acc bits (int32 / engine 48) | DWU products (20-bit) | multiplier range | shifts | activation |
|---|---|---|---|---|---|---|
| CONV_2D | [1, 25, 10, 172] | 21 (ok / ok) | – | 1080105281..2106561210 | -10..-6 | RELU |
| DEPTHWISE_CONV_2D | [1, 13, 5, 172] | 19 (ok / ok) | 19 ok | 1075318885..2131348331 | -8..-5 | RELU |
| CONV_2D | [1, 13, 5, 172] | 23 (ok / ok) | – | 1084861051..2139622557 | -9..-7 | RELU |
| DEPTHWISE_CONV_2D | [1, 13, 5, 172] | 19 (ok / ok) | 19 ok | 1082668002..2135931781 | -7..-5 | RELU |
| CONV_2D | [1, 13, 5, 172] | 23 (ok / ok) | – | 1094349345..2084080099 | -9..-7 | RELU |
| DEPTHWISE_CONV_2D | [1, 13, 5, 172] | 19 (ok / ok) | 19 ok | 1075219567..2106241895 | -7..-5 | RELU |
| CONV_2D | [1, 13, 5, 172] | 23 (ok / ok) | – | 1076127879..2140142463 | -8..-7 | RELU |
| DEPTHWISE_CONV_2D | [1, 13, 5, 172] | 20 (ok / ok) | 20 ok | 1080168862..2143111194 | -8..-6 | RELU |
| CONV_2D | [1, 13, 5, 172] | 23 (ok / ok) | – | 1074993181..2144280546 | -8..-7 | RELU |
| FULLY_CONNECTED | [1, 12] | 23 (ok / ok) | – | 1433554167..1433554167 | -9..-9 | NONE |

| Layer | Engine | Tiles | Passes | Cycles [prediction] | Rule |
|---|---|---:|---:|---:|---|
| CONV_2D [1, 25, 10, 172] | CIM | 11 | 2750 | 24783 | passes x 9 + 33 |
| DEPTHWISE_CONV_2D [1, 13, 5, 172] | DWU | 0 | 0 | 14635 | 25 groups x 65 positions x 9 chunks + 10 |
| CONV_2D [1, 13, 5, 172] | CIM | 33 | 2145 | 19336 | passes x 9 + 31 |
| DEPTHWISE_CONV_2D [1, 13, 5, 172] | DWU | 0 | 0 | 14635 | 25 groups x 65 positions x 9 chunks + 10 |
| CONV_2D [1, 13, 5, 172] | CIM | 33 | 2145 | 19336 | passes x 9 + 31 |
| DEPTHWISE_CONV_2D [1, 13, 5, 172] | DWU | 0 | 0 | 14635 | 25 groups x 65 positions x 9 chunks + 10 |
| CONV_2D [1, 13, 5, 172] | CIM | 33 | 2145 | 19336 | passes x 9 + 31 |
| DEPTHWISE_CONV_2D [1, 13, 5, 172] | DWU | 0 | 0 | 14635 | 25 groups x 65 positions x 9 chunks + 10 |
| CONV_2D [1, 13, 5, 172] | CIM | 33 | 2145 | 19336 | passes x 9 + 31 |
| AVERAGE_POOL_2D [1, 1, 1, 172] | fused into the previous layer's requantisation | 0 | 0 | 0 |  |
| FULLY_CONNECTED [1, 12] | CIM | 3 | 3 | 110 | passes x 9 + 83 |

Tiles: network 146 + front-end 8 = **154** (10 macros of 16); largest layer 33; activation tensor up to 6250 words (two buffers of 1,250 today).
Fits today's hardware: tiles False, activation memory False, depthwise unit's 3x3 stride-1 layers False, operators True.
Network cycles [prediction]: **160777**; worst hop 173008; lowest real-time clock 9.216000000000001 MHz.
Energy per inference [E]: **2351.3 nJ**
; power [E] at 20 ms / 40 ms / U: 196.20 / 137.23 / 85.63 uW

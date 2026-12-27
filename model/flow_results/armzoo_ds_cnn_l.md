# armzoo_ds_cnn_l: HopCIM flow report

Model `ds_cnn_l_quantized.tflite`; operators AVERAGE_POOL_2D, CONV_2D, DEPTHWISE_CONV_2D, FULLY_CONNECTED, RESHAPE, SOFTMAX.

**Exact:** 152 inputs (random and extremes, 100 GSC test clips through HopCIM's integer MFCC (MLPerf's front-end)): every operator's output equal to TFLite's reference kernels: **yes** (class differs on 0).

| Layer | Out | acc bits (int32 / engine 48) | DWU products (20-bit) | multiplier range | shifts | activation |
|---|---|---|---|---|---|---|
| CONV_2D | [1, 25, 10, 276] | 21 (ok / ok) | – | 1077711413..2143554189 | -10..-6 | RELU |
| DEPTHWISE_CONV_2D | [1, 13, 5, 276] | 19 (ok / ok) | 19 ok | 1078107935..2137283096 | -8..-5 | RELU |
| CONV_2D | [1, 13, 5, 276] | 23 (ok / ok) | – | 1077156954..2146517786 | -10..-8 | RELU |
| DEPTHWISE_CONV_2D | [1, 13, 5, 276] | 19 (ok / ok) | 19 ok | 1082842143..2139797012 | -7..-5 | RELU |
| CONV_2D | [1, 13, 5, 276] | 23 (ok / ok) | – | 1075074348..2146943569 | -8..-7 | RELU |
| DEPTHWISE_CONV_2D | [1, 13, 5, 276] | 19 (ok / ok) | 19 ok | 1087571567..2135205075 | -8..-6 | RELU |
| CONV_2D | [1, 13, 5, 276] | 23 (ok / ok) | – | 1074439097..2146910146 | -8..-7 | RELU |
| DEPTHWISE_CONV_2D | [1, 13, 5, 276] | 19 (ok / ok) | 19 ok | 1076878190..2140815745 | -8..-6 | RELU |
| CONV_2D | [1, 13, 5, 276] | 23 (ok / ok) | – | 1078670144..2145974540 | -9..-7 | RELU |
| DEPTHWISE_CONV_2D | [1, 13, 5, 276] | 19 (ok / ok) | 19 ok | 1074917324..2147436115 | -9..-6 | RELU |
| CONV_2D | [1, 13, 5, 276] | 23 (ok / ok) | – | 1079907684..2124548677 | -9..-8 | RELU |
| FULLY_CONNECTED | [1, 12] | 23 (ok / ok) | – | 1837785282..1837785282 | -10..-10 | NONE |

| Layer | Engine | Tiles | Passes | Cycles [prediction] | Rule |
|---|---|---:|---:|---:|---|
| CONV_2D [1, 25, 10, 276] | CIM | 18 | 4500 | 40533 | passes x 9 + 33 |
| DEPTHWISE_CONV_2D [1, 13, 5, 276] | DWU | 0 | 0 | 23410 | 40 groups x 65 positions x 9 chunks + 10 |
| CONV_2D [1, 13, 5, 276] | CIM | 90 | 5850 | 52681 | passes x 9 + 31 |
| DEPTHWISE_CONV_2D [1, 13, 5, 276] | DWU | 0 | 0 | 23410 | 40 groups x 65 positions x 9 chunks + 10 |
| CONV_2D [1, 13, 5, 276] | CIM | 90 | 5850 | 52681 | passes x 9 + 31 |
| DEPTHWISE_CONV_2D [1, 13, 5, 276] | DWU | 0 | 0 | 23410 | 40 groups x 65 positions x 9 chunks + 10 |
| CONV_2D [1, 13, 5, 276] | CIM | 90 | 5850 | 52681 | passes x 9 + 31 |
| DEPTHWISE_CONV_2D [1, 13, 5, 276] | DWU | 0 | 0 | 23410 | 40 groups x 65 positions x 9 chunks + 10 |
| CONV_2D [1, 13, 5, 276] | CIM | 90 | 5850 | 52681 | passes x 9 + 31 |
| DEPTHWISE_CONV_2D [1, 13, 5, 276] | DWU | 0 | 0 | 23410 | 40 groups x 65 positions x 9 chunks + 10 |
| CONV_2D [1, 13, 5, 276] | CIM | 90 | 5850 | 52681 | passes x 9 + 31 |
| AVERAGE_POOL_2D [1, 1, 1, 276] | fused into the previous layer's requantisation | 0 | 0 | 0 |  |
| FULLY_CONNECTED [1, 12] | CIM | 5 | 5 | 128 | passes x 9 + 83 |

Tiles: network 473 + front-end 8 = **481** (31 macros of 16); largest layer 90; activation tensor up to 10000 words (two buffers of 1,250 today).
Fits today's hardware: tiles False, activation memory False, depthwise unit's 3x3 stride-1 layers False, operators True.
Network cycles [prediction]: **421116**; worst hop 433347; lowest real-time clock 22.528 MHz.
Energy per inference [E]: **5658.2 nJ**
; power [E] at 20 ms / 40 ms / U: 488.14 / 346.50 / 222.56 uW

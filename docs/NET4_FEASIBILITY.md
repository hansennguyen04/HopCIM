# A fourth network, predicted by the flow before it runs: feasibility

2026-12-18. **No run of any network below has been made, in RTL or on the board.** This file records which networks were looked at and why one
was chosen, before any result exists.

**Question.** Can the flow (`model/hopcim_flow.py`) predict the cycles of a published network that HopCIM has never run, before it runs? So far it
only reproduces predictions that hand-written scripts made (`FLOW.md` §3.5).

**Rule for the choice, fixed before looking at any result:** a published int8 TFLite file, used unchanged, with an open licence; it runs on the committed
RTL without any change; it fits the 128-tile board build in one piece.

## 1. Candidates

All int8 models on this computer from MLPerf Tiny, plus ARM's ML-Zoo keyword spotting models without depthwise layers. The ML-Zoo files were fetched
from `Arm-Examples/ML-zoo` at commit `fec0bb5` (Git LFS media), each SHA-256 equal to its LFS pointer, stored in `~/APlus_Project/ml_zoo_kws/cnn_dnn_fec0bb5/`
(not in the repository). Tiles and cycles below are the flow's (`--seq cim_gseq`).

| Model | Operators | Tiles | What blocks it |
|---|---|---:|---|
| MLPerf Tiny streaming wake word | conv, depthwise, FC | 45 | `cim_gseq` has no depthwise layers |
| MLPerf Tiny visual wake words | conv, depthwise, pool, FC | 202 | depthwise; tiles |
| Larger ResNet in MLPerf Tiny's image-classification folder | as ResNet8 | 507 | Cin 40, 80, 160 (the RTL takes 3, 16, 32, 64); tiles |
| ARM CNN-S / M / L | conv 10 × 4 (stride 1 × 1, 2 × 1, VALID, Cin 1), FC | 78 / 182 / 508 | the RTL's convolution takes 1 × 1 or 3 × 3, stride 1 or 2 on both axes, SAME padding, square maps of 8, 16, 32 (`rtl/cim_gseq.sv` header) |
| ARM DNN-M / L | FC only | 196 / 511 | more than 128 tiles |
| **ARM DNN-S** | **FC only (4 layers)** | **93** | **nothing found** |

## 2. ARM DNN-S

`dnn_s_quantized.tflite`, SHA-256 `cbc9be800da22587…`, Apache-2.0 (`definition.yaml`), from "Hello Edge" (Zhang et al., arXiv 1711.07128). ARM reports
82.11 % on the Google Speech Commands test set with its own features (25 frames × 10 MFCC); HopCIM's front-end computes MLPerf's features, so no accuracy
on HopCIM's audio path can be claimed.

| Layer | In → out | Row tiles, column tiles | z_in, z_out | Activation | Shift | max \|bias\| |
|---|---|---|---|---|---:|---:|
| d0 | 250 → 144 | 4 (last: 58 inputs), 9 | 100, −128 | ReLU | 6 | 112 |
| d1 | 144 → 144 | 3 (last: 16 inputs), 9 | −128, −128 | ReLU | 8 | 763 |
| d2 | 144 → 144 | 3 (last: 16 inputs), 9 | −128, −128 | ReLU | 6 | 512 |
| d3 | 144 → 12 | 3 (last: 16 inputs), 1 | −128, 23 | none | 9 | 663 |

Against the dense mode's limits (`rtl/cim_gseq.sv`): one multiplier per layer, right shift 0 to 15, bias of 24 bits, up to 15 row and 63 column tiles,
16 records, 448 parameter entries: all within. Accumulators need 22 bits (engine 48).

- **Exact:** the flow's integer model equals TFLite's reference kernels on 52 inputs (2 extreme, 50 random), every layer.
- **TFLite Micro, not desktop TFLite:** in d3 one reachable accumulator value, −120412, gives a different output with desktop TFLite's single-precision
  constant (`research_discovery/20261217_toycar/accumulator_values.py`), as −88337 does in the anomaly detection model. Expected outputs must come from TFLite Micro.
- **Hardware:** no RTL change, and no new bitstream: the anomaly detection board bitstream has the dense mode and 128 tiles.
- **The flow's prediction today: 990 cycles, go to done** (369 + 279 + 279 + 63; rule `cfd1a4b`), 93 passes.

### A difference between the flow and the RTL, found here

The flow's word count for dense layers (copied from `ad_sched.py`) gives a short last row tile fewer words: [8, 8, 2] for 144 inputs. The RTL gathers
the same number of words in every row tile of a layer, set by one code: 1, 2 or 4 for a single row tile of up to 8, 16 or 32 inputs, and 8 otherwise
(a single tile of 33 to 64 inputs, or more than one row tile). The anomaly detection network had no layer where the two differ, so its prediction was not affected.

For DNN-S the cycles are the same with both (990): every pass gathers at most 8 words, and passes are then 9 cycles apart. The two would differ for a
single row tile of 17 to 24 or 33 to 56 inputs. The flow should follow the RTL as documented, as a new rule version, before any prediction is frozen.

## 3. What a DNN-S test would and would not show

**Would show:** the flow, given a published model file it has never seen, gives its tiles, cycles and (if the flow also writes the descriptors) the
hardware program, and these hold in RTL and on the board, at the first attempt. New for exactness: short last row tiles inside multi-tile layers, where
the gather reads words beyond the vector and zero weight rows must cancel them, and an input of 250 bytes (not a multiple of 8).

**Would not show:** the cycle rule in a new regime. Every DNN-S pass gathers 8 words or fewer and is paced by the engine, as in the anomaly detection
network. The same operator on the same sequencer: a reviewer will say so, and the paper must say it first.

**A stronger test, with RTL work:** ARM CNN-S (78 tiles, fits the board). Its first convolution has one input channel and a 10 × 4 kernel: 40 words per
pass, so the gather and not the engine sets the pace, a regime no built network has had. It needs a more general convolution in `cim_gseq` (rectangular
kernels, a stride per axis, VALID padding, Cin 1 and 28, maps of 49 × 10) and a flatten into a dense layer. The rule would have to be extended first and
frozen with its own gate.

## 4. If DNN-S is chosen

1. Fix the flow's dense word count to the RTL's (a new rule version; the self-check must still reproduce all three frozen predictions).
2. Let the flow write the dense records, parameters and tiles (today `model/gen_ad_vectors.py` does this for one network).
3. Gate document with the prediction and the exactness targets, frozen and committed before any run.
4. RTL simulation, then the board on the anomaly detection bitstream.

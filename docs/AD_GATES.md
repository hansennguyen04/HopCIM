# Third network on HopCIM (anomaly detection): gates, frozen before the RTL

**Frozen 2026-12-17, before any RTL, approved by the student.** This file is never edited; errata go elsewhere.

**Question.** Does the cycle rule that was frozen for ResNet8 predict a network it has never seen, made of a layer type it has never seen,
before that network's RTL exists? And are the outputs still equal to TensorFlow Lite Micro's?

Model: MLPerf Tiny's published `ad01_int8.tflite`, unchanged (sha256 `87cf2419…c106ba24`): 10 fully connected layers, 640 inputs, 640 outputs.

## 1. What is built

A dense mode in the descriptor-driven sequencer `rtl/cim_gseq.sv`, behind a parameter `SEQ_DENSE` (default 0, needs `SEQ_NET2`). A fully
connected layer runs as a 1 x 1 convolution on a 1 x 1 map. `cim_engine.sv` and `cim_seq.sv` are not changed. RTL simulation and
out-of-context synthesis only, with 272 tiles; no board build (the weights alone are 266 KiB, and the board has 256 KiB of CPU memory).

## 2. Design, fixed here

**Only these parts may change.** None of them adds or removes a cycle:
- **Record:** the two unused words of a layer record hold the dense flag, the column tiles (up to 40), and a wider tile and parameter base.
- **Gather address:** row tile r reads activation words 8r to 8r + 7. Layers alternate between two activation banks.
- **Widths:** column-tile counters 3 to 6 bits, tile number 7 to 9 bits, parameter memory 1,024 to 2,048 entries (1,680 used).
- **CPU access, while idle:** activation writes through the debug window (for the 640 inputs), and a 2-bit bank register for weights above 128 KiB.

**These may not change:** one gathered word per cycle, when a pass may start, when an input bank may be rewritten, two requantisation lanes and their
stages, write-back, and the barrier between layers. If the design turns out to need such a change, AD3 has failed and is reported so.

## 3. Prediction (`model/ad_sched.py`, `model/ad_prediction.json`)

**2,756 cycles per window**, go to done. 266 passes, 266 tiles.

| Layer | d0 | d1 | d2 | d3 | d4 | d5 | d6 | d7 | d8 | d9 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| In, out | 640, 128 | 128, 128 | 128, 128 | 128, 128 | 128, 8 | 8, 128 | 128, 128 | 128, 128 | 128, 128 | 128, 640 |
| Row x column tiles | 10 x 8 | 2 x 8 | 2 x 8 | 2 x 8 | 2 x 1 | 1 x 8 | 2 x 8 | 2 x 8 | 2 x 8 | 2 x 40 |
| Cycles | 765 | 180 | 180 | 180 | 54 | 101 | 180 | 180 | 180 | 756 |

The rule is the convolution rule of `model/resnet_sched.py` (frozen at `b610c36`), with its constants imported and none changed: 2,737 cycles. Added to
it are the two residuals the ResNet8 RTL showed: +1 per layer, and +9 once per run. With them, the same code gives the RTL's count for all nine ResNet8
convolutions (the script checks this before it predicts).

The earlier figure of 3,224 cycles assumed the keyword sequencer's rule. It does not apply to this sequencer and is withdrawn.

**How blind this is.** The network and the layer type are new to the rule. The sequencer is not: the +1 and +9 were measured on it, and the author of the
prediction has read its RTL and will write the dense mode. Section 2 therefore lists what may change, so that the RTL cannot be fitted to the number.

## 4. Expected outputs, fixed here (`model/ad_reference.py`, `model/ad_reference.json`)

The reference is TensorFlow Lite **Micro** (`0.dev20261112231828-gc0ecf6f`), not HopCIM's own model. Desktop TensorFlow Lite differs from it for one
accumulator value of the last layer, -88337 (`docs/FLOW.md`, section 4).

| Set | Windows | SHA-256 of the outputs |
|---|---:|---|
| Real: the benchmark's 248 official recordings, 196 windows each | 48,608 | `a7d3086c7776ec8efbdd4d2f46a1638c24cbdde7b5c67931f7b1875f246e4e54` |
| Stress: constant extremes, two-level patterns, random | 2,000 | `25b61cd9499b9373d53490f0401a578e491578f8f126d0c95014b5ccc84fb30d` |

HopCIM's integer model already gives both, with 0 wrong values. The AUC on the real set is 0.862 (unverified; target 0.85). The value -88337 occurs 222
times in the real set.

## 5. Gates

| | Gate | Pass |
|---|---|---|
| AD1 | Every layer, RTL | all 10 layer outputs of the 20 windows named in `ad_reference.json` equal the integer model; 10 of those windows contain -88337: 0 errors |
| AD2 | Every window, RTL | the outputs of both sets have the SHA-256 values above; 0 lost results |
| AD3 | Cycles | total within 1 % of 2,756 (2,729 to 2,783) and every layer within 3 cycles. Whether it is **exact in every layer** is reported separately |
| AD4 | Existing designs | with `SEQ_DENSE = 0`: regression 68 of 68; ResNet8 exact on 20 images in 155,814 cycles; `cim_engine.sv` and `cim_seq.sv` identical to commit `95ba77f`; out-of-context synthesis of the endpoint with ResNet8 gives the same cell counts before and after |
| AD5 | Size and timing | out-of-context synthesis for the XC7A100T with 272 tiles meets 15.36 MHz (setup slack >= 0). LUT, registers, block RAM and DSP are reported, whatever they are |
| AD6 | Broken variants | all five caught: (a) the row tile ignored in the gather address; (b) the column counter wrapping at 8; (c) the accumulate flag dropped; (d) the parameter base of the previous layer; (e) desktop TensorFlow Lite's multiplier in the last layer (1,462,485,078 for 1,462,485,049), which must give **exactly 222** wrong values on the real set. The unbroken design shows 0 violations of the bank-rewrite margin check |

**If a gate fails**
- AD1, AD2, AD4 or AD6 is a defect. It is fixed and rerun, and no threshold moves.
- AD3 is judged on the first RTL that passes AD1 and AD2. A miss is reported as a miss: the prediction is not recomputed, and the RTL is not changed to
  reach it. If a later fix changes the cycles, both counts are reported.
- AD5 failing is reported, and the student decides what to do.

**What each result allows the paper to say**

| AD3 | Allowed |
|---|---|
| Exact in every layer | "The cycles of a third network were predicted exactly, before its RTL" |
| Within the limits, not exact | "... predicted within x %", with the layers that differ |
| Outside the limits | The rule did not carry over to fully connected layers, with the cause |

**Not claimed, whatever the result:** power or energy; a board run; real-time use; HopCIM's own front-end (the features are the benchmark's: 128 mel bands in floating
point); speed against other chips; a new application (EPIC and Li et al. run this task in silicon). The cost is stated with the result: 272 tiles are 2.1 times today's 128.

## 6. The freeze commit

It holds this file and its `.sha256`, `model/ad_sched.py`, `model/ad_prediction.json`, `model/ad_reference.py`, `model/ad_reference.json` and
`model/hopcim_flow.py` and `docs/FLOW.md` (used or cited here, not committed until now). No RTL file changes in it. The recordings are not committed (CC BY-NC-SA 4.0).

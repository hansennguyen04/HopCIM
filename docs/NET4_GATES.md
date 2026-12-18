# Fourth network (ARM DNN-S), program and cycles from the flow before it runs: gates

**Frozen 2026-12-18, before any run of this network, approved by the student.** SHA-256 in `NET4_GATES.sha256`. This file is never edited;
errata go to the results file.

**Question.** Given a published model file it has never seen, does the flow (`model/hopcim_flow.py`) write a hardware program that gives TensorFlow Lite
Micro's outputs, and predict its cycles, before the network ever runs? Until now the flow only reproduced predictions that hand-written scripts had made
(`FLOW.md` §3.5).

Model: ARM ML-Zoo `dnn_s_quantized.tflite` (Apache-2.0), unchanged, SHA-256 `cbc9be800da22587…`, fetched at ML-Zoo commit `fec0bb5`. Four fully
connected layers: 250 → 144 → 144 → 144 → 12. Why this one: `NET4_FEASIBILITY.md` (the only candidate that needs no hardware change).

## 1. What is built

**No hardware.** The committed RTL, unchanged (`rtl/` as at `704882a`), with the dense mode; on the board, the anomaly detection bitstream of BT4
(`xheep_nexys_bscan_cim128kad.bit`, SHA-256 `f73653da787d77cd…`). New are only: a generic bench that loads whatever program the flow wrote, the
vectors, a firmware program for the board, and the scripts that run them.

## 2. The program, written by the flow (`--emit`), fixed here

`hopcim_flow.py <model> --seq cim_gseq --emit tb/net4_vec`, rule `net4`. The files are used as written; none is edited by hand.

| | |
|---|---|
| Weight tiles | 93 (36 + 27 + 27 + 3); unused rows of short row tiles are zero |
| Parameter entries | 448 (bias, multiplier, right shift) |
| Records | 4 dense layers; banks 0 → 1 → 0 → 1 → 0 |
| SHA-256 | in `model/net4_prediction.json` (`files`) |

For the anomaly detection network the same code writes, byte for byte, the program that passed AD1 to AD6 (`--self-check`).

## 3. Prediction (`model/net4_prediction.json`)

**990 cycles, go to done.** 93 passes. Rule `net4`: the pass loop of `resnet_sched.py` (frozen at `b610c36`) with the two residuals frozen at `cfd1a4b`
(+1 per layer, +9 for the run's first layer), and the dense word count as the RTL gathers it (`NET4_FEASIBILITY.md` §2). Every pass gathers 8 words.

| Layer | d0 | d1 | d2 | d3 |
|---|---:|---:|---:|---:|
| In, out | 250, 144 | 144, 144 | 144, 144 | 144, 12 |
| Row × column tiles | 4 × 9 | 3 × 9 | 3 × 9 | 3 × 1 |
| Cycles | 369 | 279 | 279 | 63 |
| Run of d0 to here | 369 | 648 | 927 | **990** |

**How blind this is.** The model file is new to the flow, and the flow wrote its program. But the operator is not new: the dense mode, its pacing (8 words
a pass, passes 9 cycles apart) and both residuals were all seen on the anomaly detection network and ResNet8. The rule's author has read the RTL, and changed
the dense word count after reading it (before any run; it does not change any DNN-S number). Nothing in the hardware may change (§6), so the hardware cannot
be fitted to the number.

## 4. Expected outputs, fixed here (`model/net4_reference.py`, `model/net4_reference.json`)

TensorFlow Lite **Micro** (`0.dev20261112231828-gc0ecf6f`), every tensor kept: the output of every layer, the last being the logits. HopCIM's integer model
already gives all of them, with 0 wrong values.

| Set | Inputs | SHA-256 of the logits |
|---|---:|---|
| Real: the 4,890 test clips used throughout, with ARM's own features (TensorFlow's spectrogram and MFCC, 40 ms windows and stride, 10 coefficients) | 4,890 | `cc41dce4753bded25eb16b720706c0cc499a7d25eb325594178ee5ace713ed85` |
| Stress: constant extremes, 16 two-level patterns, random | 2,000 | `77be1c71ef85668f5ffb5bf757ae5dd8d2fec5dd71435eb416cfa0c26ad9acbc` |

The SHA-256 of every layer's outputs is in the JSON too. Every layer is compared on 20 inputs named there: 10 real, the 2 extremes and 8 patterns.

The value -120412, where desktop TensorFlow Lite and TensorFlow Lite Micro differ in the last layer, occurs in none of these inputs. This test cannot
tell the two apart (the anomaly detection test could).

## 5. Gates

| | Gate | Pass |
|---|---|---|
| N1 | The flow's program | the bench and the firmware load the files the flow wrote, with the SHA-256 of §2; no file edited |
| N2 | Every layer, RTL | the 20 inputs, all 4 layers: 8,880 values equal TensorFlow Lite Micro's; 0 lost results; 0 violations of the bank-rewrite margin check |
| N3 | Every input, RTL | the logits of both sets have the SHA-256 values of §4; 0 lost results |
| N4 | Cycles, RTL | total within 1 % of 990 (980 to 1,000) and every layer within 3 cycles. Whether it is **exact in every layer** is reported separately |
| N5 | No hardware change | `git diff 704882a -- rtl/` is empty when N2 to N4 run; the board uses the BT4 bitstream (same SHA-256) |
| N6 | The test can fail | four broken programs, each made from the flow's files by a script and each reported wrong by N2: (a) non-zero weights in the unused rows of d1's last row tile (the words gathered beyond the vector then count); (b) d0's input zero point 99 instead of 100; (c) d3's right shift 8 instead of 9; (d) d1's record with 2 row tiles instead of 3 |
| N7 | Board | the same firmware first in the system simulation, which fixes K (go to interrupt minus go to done) before the board is used; then on the board: the 20 inputs, every layer, 8,880 values, 0 wrong; all 80 runs (20 inputs × runs of 1 to 4 layers) = prediction + K, exactly |

## 6. Rules

- No gate moves after a result. A miss is reported as a miss.
- **No hardware change is allowed.** If the network needs one, the test stops and is reported so.
- N1 to N3 failing is a defect of the flow or the bench. It is reported in the results as such ("the flow's first program was wrong in ..."), then fixed and
  rerun. "At the first attempt" may only be said if no fix was needed.
- N4 is judged on the first run that passes N2 and N3. The prediction is not recomputed. If a fix changes the cycles, both counts are reported.
- On the board, a loading fault, a cable fault or a timeout may be repeated, and every attempt is logged. A finished run with wrong values is a result.

## 7. What may be said afterwards

| N2 to N4 and N7 | Allowed |
|---|---|
| All pass, cycles exact in every layer | "Given a published model file (ARM's DNN-S), the flow wrote the hardware program and predicted the cycles of every layer before the network ever ran; in RTL simulation (6,890 inputs) and on an FPGA (20 inputs, every layer) the outputs equal TensorFlow Lite Micro and the cycles equal the prediction" |
| All pass, cycles within the limits | the same, "predicted within x %", with the layers that differ |
| A gate fails | what failed, and why |

**Always said with it:** the operator, the pacing and both residuals were already seen on the anomaly detection network, so this tests the flow's path from
a model file to a working program, not the cycle rule in a new regime.

**Not claimed, whatever the result:** accuracy (the 78.4 % in `net4_reference.json` only checks the feature pipeline: Python features, another test split
than ARM's 82.11 %); HopCIM's own front-end (it computes MLPerf's features, not these); power or energy; real-time use; any advantage of CIM; "first".

## 8. Order of work

1. This file is approved, frozen and committed with `model/hopcim_flow.py`, `model/net4_reference.py`, `model/net4_reference.json`,
   `model/net4_prediction.json`, `docs/NET4_FEASIBILITY.md` and `docs/FLOW.md`.
2. The generic bench, the vectors, the broken programs (N6), and the RTL runs: N1 to N6.
3. The firmware; the system simulation fixes K, which is written into the results file and committed before the board is used.
4. The student runs the board (N7).
5. Results in `NET4_RESULTS.md`.

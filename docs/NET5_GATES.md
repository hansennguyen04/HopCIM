# Fifth network (ARM CNN-S): the cycle rule where the gather sets the pace: gates

**Frozen 2026-12-18, approved by the student, before any RTL of this mode: no RTL, no bench, no bitstream existed.** This file and
[`NET5_DESIGN.md`](NET5_DESIGN.md) are frozen together (SHA-256 in `NET5_GATES.sha256`) and never edited; errata go to the results file.

**Question.** Does the cycle rule, with its constants unchanged since ResNet8 (`b610c36`, residuals `cfd1a4b`), predict a layer whose pace is
set by the gather, before the RTL of the mode that runs it exists? Every layer built so far gathers at most 9 words per pass and is paced by
the engine, so the rule's gather term has never decided a count. DNN-S tested the flow's path from a model file to a program
(`NET4_RESULTS.md`), not the rule. CNN-S's first convolution gathers 40 words per pass.

Model: ARM ML-Zoo `cnn_s_quantized.tflite` (Apache-2.0), unchanged, SHA-256 `32d791ecf6e111af…`, fetched at ML-Zoo commit `fec0bb5` (ARM: 90.18 %
on its test set). Two convolutions (10 × 4 kernels, VALID, strides 1 × 1 and 2 × 1, 28 and 30 channels) and three fully connected layers:
49 × 10 × 1 → 40 × 7 × 28 → 16 × 4 × 30 → 16 → 128 → 12.

## 1. What is built

The general convolution mode of `cim_gseq`, exactly as `NET5_DESIGN.md` specifies it, behind a new build parameter (`GCONV`; endpoint
`SEQ_GCONV`; X-HEEP patch `0011`, flag `use_cim_gconv`). Nothing else in the RTL changes. A new board bitstream with it (128 tiles, 256 KiB).
New besides: the bench's build with `GCONV`, the vectors, a board program, the scripts.

## 2. The program, written by the flow before the RTL

`hopcim_flow.py <model> --seq cim_gseq --gseq-rule net5 --emit tb/net5_vec`. The files are used as written; none is edited by hand.

| | |
|---|---|
| Weight tiles | 84 (c0 2, c1 40, d2 32, d3 8, d4 2); rows a layer does not use are zero |
| Parameter entries | 224 (bias, multiplier, right shift per channel; padded channels 0) |
| Records | 2 in the general mode, 3 dense; banks 0 → 1 → 0 → 1 → 0 → 1 |
| SHA-256 | in `model/net5_prediction.json` (`files`): `tiles.hex` `16a36407…`, `params.hex` `15be7ecd…`, `desc.hex` `4a0a73ec…`, `net.hex` `2a4de3cf…` |

The rule `net5` equals `net4` on every operation of the three networks built so far, and writes DNN-S's frozen program byte for byte
(`hopcim_flow.py --self-check`).

## 3. The prediction

Go to done, rule `net5`: the pass loop of `b610c36` with its constants, +1 per layer and +9 for the run's first record (`cfd1a4b`). New is
only the word count of the general mode (`NET5_DESIGN.md` §3), fixed before the RTL.

| Layer | Positions × R × C | Words per pass | Paced by | Predicted cycles |
|---|---|---:|---|---:|
| c0 | 280 × 1 × 2 | 40 | **the gather** (first time) | 22,446 |
| c1 | 64 × 20 × 2 | 8 | the engine | 23,076 |
| d2 | 1 × 32 × 1 | 8 | the engine | 324 |
| d3 | 1 × 1 × 8 | 2 | the engine | 102 |
| d4 | 1 × 2 × 1 | 8 | the engine | 54 |
| **Total** | 3,162 passes | | | **46,002** |

Runs of 1 to 5 layers, go to done: 22,446 / 45,522 / 45,846 / 45,948 / 46,002. If the gather lost one cycle per pass in c0 (a turnaround
between vectors), c0 would take 22,446 + 560 = 23,006.

## 4. The expected outputs (`model/net5_reference.py`, `model/net5_reference.json`)

TensorFlow Lite Micro, every layer, on two sets:

| Set | Inputs | Logits SHA-256 |
|---|---:|---|
| real: the 4,890 test clips, ARM's feature code (40 ms windows, 20 ms stride, 10 coefficients) | 4,890 | `618c088058166cf61bef0d36942d164eb9844ea6d29efe0493938092ffd90942` |
| stress: two constant extremes, 16 two-level patterns, random (seed 20261218) | 2,000 | `c92377d40a94a57491bcd91269cc910d24f56ef5288b493ade3e811ee2508e19` |

Checked before any RTL: HopCIM's integer model equals TensorFlow Lite Micro in every layer of both sets (0 wrong). The flow's program, run by
`model/gseq_program_model.py` as the design note specifies the hardware, does too: 0 wrong values in every layer, and every padded channel
holds the clamped output zero point. The value −293822 (desktop TensorFlow Lite ≠ TensorFlow Lite Micro in d4) occurs in no input, so this test
cannot tell the two apart. Every-layer inputs (gates G2 and G7): real 0, 489, …, 4,401 and stress 0 to 9.

## 5. Gates

| | Gate | Pass |
|---|---|---|
| G1 | The flow's program | the bench and the board program load the files the flow wrote, with the SHA-256 of §2; no file edited |
| G2 | Every layer, RTL | the 20 inputs, all 5 layers: every byte c0 and c1 store and every output of d2 to d4, 223,280 bytes (real channels = TensorFlow Lite Micro, padded channels = the clamped output zero point); 0 lost results; 0 violations of the bank-rewrite margin check |
| G3 | Every input, RTL | the logits of both sets have the SHA-256 values of §4; 0 lost results |
| G4 | Cycles, RTL | total within 1 % of 46,002 (45,542 to 46,462) and every layer within 3 cycles, **c0 included**. Whether it is exact in every layer is reported separately, c0 on its own |
| G5 | Nothing else changed | (a) in a `GCONV` build the earlier benches give their frozen outputs and cycles: DS-CNN 67,789, ResNet8 155,814, anomaly detection 2,756, DNN-S 990; the regression suite passes; (b) with `GCONV = 0`, synthesis gives the same cell counts as `704882a`; (c) the `GCONV` bitstream meets timing at 15.36 MHz (setup and hold slack positive) |
| G6 | The test can fail | six broken variants, each caught: RTL (a) byte mode always reads lane 0, (b) taps restart at every row tile, (c) one idle cycle after every vector of the general mode — caught by G4; program, made from the flow's files by a script, (d) c1's SY 440 instead of 448, (e) d2's rows packed (30 per position) instead of as stored, (f) c0's input zero point 101 instead of 102; (a), (b), (d) to (f) caught by G2 |
| G7 | Board | the board program first in the system simulation, which fixes K (go to interrupt minus go to done) before the board is used. On the board, with the `GCONV` bitstream: the 20 inputs, every layer (c0 and c1 by CRC-32 of the whole stored map, d2 to d4 byte by byte), 0 wrong; all 100 runs (20 inputs × runs of 1 to 5 layers) = prediction + K, exactly; the same bitstream runs the DS-CNN, ResNet8, anomaly detection and DNN-S programs with their earlier board results |

On the board the expected bytes of every layer (223 KB for 20 inputs) do not fit beside the weights in 256 KiB: hence CRC-32 for the two
convolution maps. An error passes a CRC-32 with probability 2^-32; in RTL simulation (G2) every byte is compared.

## 6. Rules

- No gate moves after a result. A miss is reported as a miss.
- `NET5_DESIGN.md` is the specification. An RTL that departs from it is a defect and is reported as one; the design note is not edited.
- **Fixes.** Functional defects found by G2 or G3 may be fixed, each reported ("the first RTL was wrong in ..."); the same for the flow, the
  bench or the program. **G4 is judged on the first RTL version that passes G2 and G3.** Nothing changed after that may alter a cycle count;
  if it does, both counts are reported and the first is the verdict. The prediction is not recomputed. "At the first attempt" only if no fix
  was needed.
- **Time box:** if G2 to G4 are not done by 2027-01-08, the work stops and what exists is reported. Writing the paper does not wait for it.
- On the board, a loading fault, a cable fault or a timeout may be repeated, and every attempt is logged. A finished run with wrong values is a result.

## 7. What may be said afterwards

| G2 to G4 and G7 | Allowed |
|---|---|
| All pass, cycles exact in every layer | "For ARM's CNN-S, the cycle rule, unchanged since it was frozen for ResNet8, predicted every layer before the RTL of the mode that runs it existed, including a layer paced by the gather (40 words per pass), a regime no earlier network had; in RTL simulation (6,890 inputs) and on an FPGA (20 inputs, every layer) the outputs equal TensorFlow Lite Micro and the cycles equal the prediction" |
| All pass, cycles within the limits | the same, "predicted within x %", with the layers that differ, c0 named |
| A gate fails | what failed, and why |

**Always said with it:** one author wrote the design note, the rule and the RTL, and the RTL was written after the rule to the design note's
timing contract. The test shows that a rule written at the level of that contract stays cycle-exact for a new mode built to it, including where
the gather sets the pace; it does not show that the rule predicts hardware designed without it.

**Not claimed, whatever the result:** accuracy (the 87.5 % in `net5_reference.json` only checks the feature pipeline: Python features, another
test split than ARM's 90.18 %); HopCIM's own front-end (it computes MLPerf's features, not these); power or energy; speed; real-time use; any
advantage of CIM; "first".

## 8. Order of work

1. This file and `NET5_DESIGN.md` are approved, frozen and committed with `model/hopcim_flow.py` (rule `net5`, the exact bound, the program
   writer), `model/gseq_program_model.py`, `model/net5_reference.py`, `model/net5_reference.json`, `model/net5_prediction.json`,
   `sim/logs/net5_reference.log`, and the `net5` entries of `docs/FLOW.md`, `docs/README.md` and `.gitignore`.
2. The RTL of the general mode; lint; regression; G5 (a), (b).
3. The bench, the vectors, the RTL runs and the broken variants: G1 to G4, G6.
4. X-HEEP patch `0011`, the bitstream: G5 (c).
5. The board program; the system simulation fixes K, which is written into the results file and committed before the board is used.
6. The student runs the board (G7).
7. Results in `NET5_RESULTS.md`.

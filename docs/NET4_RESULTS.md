# The fourth network (ARM DNN-S): results against its frozen gates

Gates: [`NET4_GATES.md`](NET4_GATES.md), frozen at commit `3365898` before any run of this network, SHA-256 in `NET4_GATES.sha256`, unchanged.

**Result, 2026-12-18: all seven gates pass. N1 to N6 pass in RTL at the first attempt, and the cycles equal the prediction in every layer (990 against 990).
On the board (N7) all 8,880 values are exact and all 80 runs take the prediction + K, K = 67 as fixed and committed before the board was used.**

What it shows: from ARM's published `dnn_s_quantized.tflite`, a model file it had never seen, the flow (`model/hopcim_flow.py --emit`) wrote the hardware
program and predicted every layer's cycles before the network ran. In RTL simulation the program gives TensorFlow Lite Micro's outputs on 6,890 inputs, and on
the FPGA on 20 inputs, every layer; the cycles are the predicted ones in every layer. No file of the flow, the bench or the program was changed after the first
run. Evidence class: RTL simulation, system simulation and one FPGA board; no claim about power, area efficiency, speed or accuracy.

Allowed by the gate (§7, all pass, cycles exact in every layer): "Given a published model file (ARM's DNN-S), the flow wrote the hardware program and predicted
the cycles of every layer before the network ever ran; in RTL simulation (6,890 inputs) and on an FPGA (20 inputs, every layer) the outputs equal TensorFlow Lite
Micro and the cycles equal the prediction." **Always said with it:** the operator, the pacing and both residuals were already seen on the anomaly detection
network, so this tests the flow's path from a model file to a working program, not the cycle rule in a new regime.

## Verdict

| Gate | Result | |
|---|---|---|
| N1 the flow's program | the bench (`sim/run_net4_tb.sh`) and the board program's data (`model/gen_net4_board.py`) refuse any file whose SHA-256 is not the one frozen in `model/net4_prediction.json`; both loaded the flow's four files unedited | pass |
| N2 every layer, RTL | 20 inputs × 4 layers, 8,880 values equal TensorFlow Lite Micro's; 0 lost results; 0 bank-rewrite margin violations | pass |
| N3 every input, RTL | logits of the 4,890 real inputs: SHA-256 `cc41dce4753bded2…`; of the 2,000 stress inputs: `77be1c71ef85668f…`; both the frozen values (TensorFlow Lite Micro's); 0 lost results | pass |
| N4 cycles, RTL | **990 against 990, difference 0 in every layer**; the same 990 in all 20 shards of N3 | pass, exact |
| N5 no hardware change | `git diff 704882a -- rtl/` empty when N2 to N4 ran (checked by the script) and still empty after the board run; the board ran BT4's bitstream (`f73653da787d77cd…`, checked by the board script) | pass |
| N6 the test can fail | 4 of 4 broken programs reported wrong by N2 (table below) | pass |
| N7 board | system simulation first: 8,880 values, 0 wrong; all 80 runs = prediction + 67, committed in `7a672d7`. Board: 8,880 values, 0 wrong; 0 lost results; **all 80 runs = prediction + 67**: 436 / 715 / 994 / 1,057 cycles, each with min = max; the board's log equals the simulation's line for line | pass |

N1 to N3 passed on the first run, with no fix to the flow or the bench, so "at the first attempt" may be said (gate rule 3). N4 is judged on that run.

| Layer | d0 | d1 | d2 | d3 | Total |
|---|---:|---:|---:|---:|---:|
| Predicted (flow, rule `net4`) | 369 | 279 | 279 | 63 | 990 |
| RTL | 369 | 279 | 279 | 63 | 990 |

| Broken program (N6), each made from the flow's files by `sim/run_net4_mutants.py` | Result |
|---|---|
| a. Non-zero weights in the unused rows of d1's last row tile | caught, 2,587 wrong values |
| b. d0's input zero point 99 instead of 100 | caught, 2,609 wrong values |
| c. d3's right shift 8 instead of 9 | caught, 225 wrong values |
| d. d1's record with 2 row tiles instead of 3 | caught, 2,105 wrong values |

## K, fixed before the board is used

**K = 67 cycles** (from the go write to the interrupt handler, beyond the flow's go to done). It is the same in all 80 runs (20 inputs × runs of 1 to 4 layers)
of the system simulation, with the program that will run on the board: `hopcim_dnn_nexys_15m36.elf`, sha256 `4ea4f1ec4ba51db6…`. The system simulation's
log, `sim/logs/dnn_soc.uart.log`:

```
loaded 93 tiles, 448 parameter entries, 4 records; 0 wrong column sums
run d0..d0: 436..436 cycles, predicted 369, K 67..67; d0 0 wrong bytes
run d0..d1: 715..715 cycles, predicted 648, K 67..67; d1 0 wrong bytes
run d0..d2: 994..994 cycles, predicted 927, K 67..67; d2 0 wrong bytes
run d0..d3: 1057..1057 cycles, predicted 990, K 67..67; d3 0 wrong bytes
8880 values compared, 0 wrong; 80 runs, 0 lost results; cycles - prediction: 67..67
```

The board must therefore show 436 / 715 / 994 / 1,057 cycles, each with min = max, and 0 wrong bytes: `board/board_dnn.sh` passes only if every line of the
board's log equals this one.

K belongs to the program, not to the network: the anomaly detection program has K = 68 (`AD_BOARD_RESULTS.md`). The instructions from the go write to the
handler's counter read are the same in both programs; only their addresses differ (`run_net` at 0x874 there, 0x648 here). The one-cycle difference is most
likely instruction-fetch alignment. It was not examined further; N7 compares the board with this program's own K.

## The board run (N7)

One run, 2026-12-18 10:11, `board/board_dnn.sh`, nothing repeated. Logs in `planenest/hw`: `hopcim_dnn_nexys_15m36_board_20261218_101115.uart.log`
(sha256 `2e090c424a494459…`) and `.txt` (the same without NUL and CR bytes). Program `hopcim_dnn_nexys_15m36.elf`, sha256 `4ea4f1ec4ba51db6…`, the one of
the system simulation; bitstream `xheep_nexys_bscan_cim128kad.bit`, BT4's, the one that also runs keyword spotting, ResNet8 and anomaly detection.

```
loaded 93 tiles, 448 parameter entries, 4 records; 0 wrong column sums
run d0..d0: 436..436 cycles, predicted 369, K 67..67; d0 0 wrong bytes
run d0..d1: 715..715 cycles, predicted 648, K 67..67; d1 0 wrong bytes
run d0..d2: 994..994 cycles, predicted 927, K 67..67; d2 0 wrong bytes
run d0..d3: 1057..1057 cycles, predicted 990, K 67..67; d3 0 wrong bytes
8880 values compared, 0 wrong; 80 runs, 0 lost results; cycles - prediction: 67..67
HopCIM dnn: -> PASS
```

**An error in the board script, not in the result.** The script printed "N7: NOT equal to the system simulation". Its diff showed one line only: the
firmware's own `program: the flow's files, tiles bbd1160f …` line, present in the board's log and missing from the reference. The script removed the line
`program <sha>` that `sim/run_dnn_soc.sh` puts first in the simulation's log with the pattern `^program`, which also removed the firmware's line from the
reference. The board's log has that line exactly as the simulation's log does. With the pattern corrected to the first line only, the board's log equals the
simulation's line for line (10 lines); the corrected script also reports a changed log as not equal. The gate's criteria (8,880 values, 0 wrong; all 80 runs =
prediction + K) are read from the board's own lines and do not depend on the script. The script was corrected after the run (`board/board_dnn.sh`); the board
was not run again.

## Choices the gate left open

1. **The bench** (`tb/tb_cim_dense.sv`) is generic: it reads the network table the flow wrote (`net.hex`) and loads whatever program it describes. It writes
   the input as whole 64-bit words, with zero bytes after the 250th.
2. **The board program** (`sw/applications/hopcim_dnn`) holds the flow's four files word for word (`net4vec.h`, written by `model/gen_net4_board.py` after
   the N1 check) and writes them to the endpoint as they are; it takes the layer count, output sizes and predicted cycles from `net.hex` too. Everything fits
   in the board's 256 KiB, so no weights are loaded by the debugger, unlike the anomaly detection test.
3. **The expected bytes on the board** were compared with TensorFlow Lite Micro itself, run on the same 20 inputs, every layer, when the data was generated.
4. **Each layer is compared once per input**: a run of n layers compares layer n's bytes, as in the anomaly detection test. Earlier layers of the run are
   overwritten in the ACT banks.
5. **The system simulation** uses the anomaly detection model (`sim/bin/Vtestharness_cim_ad`, 640 KiB, the board's 256 KiB first). The memory image differs
   from the program file in one word, the UART speed (`model/gen_net4_board.py sim`).

## Reproduce

```bash
~/venvs/kwsgate/bin/python model/net4_reference.py              # features of the 4,890 clips (needs kws_gate/data/test), TensorFlow Lite Micro
~/venvs/kwsgate/bin/python model/hopcim_flow.py ~/APlus_Project/ml_zoo_kws/cnn_dnn_fec0bb5/dnn_s_quantized.tflite --seq cim_gseq --emit tb/net4_vec
~/venvs/kwsgate/bin/python model/gen_net4_vectors.py && sim/run_net4_tb.sh all          # N1 to N5
python3 sim/run_net4_mutants.py                                                         # N6
~/venvs/kwsgate/bin/python model/gen_net4_board.py
xheep/build.sh <board tree> app hopcim_dnn_nexys_15m36 hopcim_dnn -DREFERENCE_CLOCK_Hz=15360000
sim/run_dnn_soc.sh                                                                      # N7, system simulation: K
board/board_dnn.sh                                                                      # N7, on the board
```

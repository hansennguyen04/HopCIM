# The fifth network (ARM CNN-S): results against its frozen gates

Gates: [`NET5_GATES.md`](NET5_GATES.md) with the design note [`NET5_DESIGN.md`](NET5_DESIGN.md), frozen at commit `564b986` before any RTL of the
general convolution mode existed, SHA-256 in `NET5_GATES.sha256`, unchanged.

**Result, 2026-12-18: all seven gates pass. G1 to G4 and G6 pass in RTL at the first attempt, and the cycles equal the prediction in every layer, the
gather-paced layer c0 included (46,002 against 46,002). On the board (G7) all 3,160 checks are exact and all 100 runs take the prediction + K, K = 68 as
fixed and committed before the board was used; the same bitstream runs DNN-S, anomaly detection, keyword spotting and ResNet8 with their earlier board
results.**

What it shows: the cycle rule, with its constants unchanged since ResNet8, predicted every layer of ARM's CNN-S before the RTL of the mode that
runs it was written, including c0, whose 40 words per pass make the gather, not the engine, set the pace: a regime no earlier network had. The first
RTL that ran gave TensorFlow Lite Micro's outputs on all 6,890 inputs and the predicted cycles in every layer; no file of the RTL, the flow, the bench or
the program was changed after that run. On the FPGA the 20 inputs give the same outputs in every layer and the predicted cycles + K in every run. Evidence
class: RTL simulation, system simulation and one FPGA board; no claim about power, area efficiency, speed or accuracy.

**Always said with it (gate §7):** one author wrote the design note, the rule and the RTL, and the RTL was written after the rule to the design note's
timing contract. The test shows that a rule written at the level of that contract stays cycle-exact for a new mode built to it, including where the
gather sets the pace; it does not show that the rule predicts hardware designed without it.

## Verdict

| Gate | Result | |
|---|---|---|
| G1 the flow's program | the bench (`sim/run_net5_tb.sh`, `model/gen_net5_vectors.py`) and the board program's data (`model/gen_net5_board.py`) refuse any file whose SHA-256 is not the one frozen in `model/net5_prediction.json`; both loaded the flow's four files unedited (`tiles.hex` `16a36407…`, `params.hex` `15be7ecd…`, `desc.hex` `4a0a73ec…`, `net.hex` `2a4de3cf…`) | pass |
| G2 every layer, RTL | 20 inputs × 5 layers, all 223,280 bytes (c0's and c1's stored maps, padded channels included, and d2 to d4) equal TensorFlow Lite Micro's (padded channels: the output zero point); 0 lost results; 0 bank-rewrite margin violations | pass |
| G3 every input, RTL | logits of the 4,890 real inputs: SHA-256 `618c088058166cf6…`; of the 2,000 stress inputs: `c92377d40a94a574…`; both the frozen values (TensorFlow Lite Micro's); 0 lost results; every one of the 6,890 inputs took 46,002 cycles | pass |
| G4 cycles, RTL | **46,002 against 46,002, difference 0 in every layer, c0 included** (table below) | pass, exact |
| G5 (a) earlier networks in a `GCONV` build | `sim/run_net5_g5a.sh`: a copy of `rtl/` whose only change is `SEQ_GCONV = 1` by default, in the board's configuration: ResNet8 20 images, 0 errors, 155,814 cycles; keyword DS-CNN 20 clips, 0 errors, 67,789; anomaly detection 20 windows × 10 layers, 0 errors, 2,756 (every layer = prediction); DNN-S 20 inputs × 4 layers, 0 errors, 990 (every layer = prediction) | pass |
| G5 (a) regression suite | `sim/run_all.sh 4`: **68 of 68 benches pass** (`sim/logs/net5_regression.log`, a copy of the suite's `regression.log`, which the repository ignores). Every bench builds the changed `cim_endpoint.sv` with `SEQ_GCONV` at its default 0; the ResNet8 bench also builds the changed `cim_gseq.sv`. A first run gave 66 of 68: the laptop had reset twice during the earlier parallel builds and left two benches' Verilator precompiled headers invalid (`sim/obj_ap_k1_c3_pd`, `sim/obj_mic_cim_ap`; "PCH files were found, but they were invalid"). Neither bench compiles `cim_gseq.sv`. With those headers deleted both passed alone, and the whole suite was then rerun clean | pass |
| G5 (b) synthesis with `GCONV = 0` | `syn/ooc.tcl`, the endpoint in the board's configuration, placed and routed out of context, Vivado 2024.1, on `rtl/` at `704882a` and now (`SEQ_GCONV` at its default 0): **all 20 primitive counts identical** (14,495 LUTs, 10,675 registers, 65.5 block-RAM tiles, 168 DSPs); `sim/logs/net5_g5b/` | pass |
| G5 (c) bitstream timing | `xheep/build.sh <tree> gconv-256` (tree from the 11-patch series, `configs/kws_nexys_256k.py`): `xheep_nexys_bscan_cim128kgconv.bit`, sha256 `c6e4d5bfa4123d93d0b4ad3a7b4d686bf173832a3fd14aff8dddd33fc96b113a`. **System clock (15.36 MHz): setup slack +15.224 ns, hold +0.229 ns, no failing endpoint in it** (BT4: +15.950, +0.227). Vivado's design-wide summary is not met, as for every earlier HopCIM bitstream: −12.902 ns setup (64 endpoints) and −0.664 ns hold (9 endpoints), all on the crossing to X-HEEP's stock, unused SPI-slave clock (BT4: −12.313 ns on 64, −0.395 ns on 7) | pass |
| G6 the test can fail | 6 of 6 broken variants caught (table below) | pass |
| G7 board | system simulation first: 3,160 checks (40 maps by CRC-32, 3,120 bytes), 0 wrong; all 100 runs = prediction + 68. **Board: 3,160 checks, 0 wrong; all 100 runs = prediction + 68; every line equals the system simulation's.** Same bitstream: DNN-S, anomaly detection (three parts), keyword spotting (60 of 60 runs exact, 67,856 cycles) and ResNet8 (20 of 20 exact, 155,882 cycles), their earlier board results (section below) | pass |

G1 to G3 passed on the first run, with no fix to the RTL, the flow, the bench or the program, so "at the first attempt" may be said (gate §6). G4 is
judged on that run. The RTL of that run: `rtl/cim_gseq.sv` sha256 `f01dc9869e7459ec…`, `rtl/cim_endpoint.sv` `e527c721be9e96ef…` (115 lines added,
39 changed against `704882a`); bench `tb/tb_cim_dense.sv` `d67f9cb475ab96e6…` (a `GCONV` parameter and larger buffers, nothing else).

| Layer | c0 | c1 | d2 | d3 | d4 | Total |
|---|---:|---:|---:|---:|---:|---:|
| Words per pass | **40** | 8 | 8 | 2 | 8 | |
| Predicted (flow, rule `net5`, frozen in `564b986`) | 22,446 | 23,076 | 324 | 102 | 54 | 46,002 |
| RTL | 22,446 | 23,076 | 324 | 102 | 54 | 46,002 |

| Broken variant (G6), `sim/run_net5_mutants.py` | Caught by | Result |
|---|---|---|
| a. RTL: byte mode always reads lane 0 | G2 | 69,343 wrong bytes |
| b. RTL: taps restart at every row tile | G2 | 17,351 wrong bytes |
| c. RTL: one idle cycle after every vector of the general mode | G4 | values right; c0 +559 cycles, c1 +0 |
| d. program: c1's SY 440 instead of 448 | G2 | 20,155 wrong bytes |
| e. program: d2's weight rows packed (30 per position) instead of as stored (32) | G2 | 2,200 wrong bytes |
| f. program: c0's input zero point 101 instead of 102 | G2 | 32,895 wrong bytes |

Variant (c) shows the regime the gate was written for. The same defect, one idle cycle after every vector, costs c0 559 cycles (one per pass but the
last) and c1 none: c1 gathers 8 words per pass, so 8 + 1 cycles still fit in the engine's 9-cycle pass and the engine hides it. Only a layer paced by
the gather can show whether the gather's timing is right, which is why no earlier network tested it.

## The bitstream

| | LUT | Registers | Block-RAM tiles | DSP | Setup / hold slack, system clock |
|---|---:|---:|---:|---:|---|
| BT4 (`ad-256`, the board's bitstream so far) | 51,086 | 45,159 | 133.5 | 169 | +15.950 / +0.227 ns |
| `gconv-256` (this gate) | 51,427 | 45,356 | 133.5 | 169 | +15.224 / +0.229 ns |
| Difference | +341 | +197 | 0 | 0 | |

The difference is between two separate place-and-route runs of the whole SoC, so it includes the tools' run-to-run variation; it is the general
mode's cost in this build, not a synthesis-only figure. With `GCONV = 0` the endpoint is cell for cell the old one (G5 (b)).

## K, fixed before the board is used

**K = 68 cycles** (from the go write to the interrupt handler, beyond the flow's go to done). It is the same in all 100 runs (20 inputs × runs of 1 to 5
layers) of the system simulation (`sim/run_cnn_soc.sh`, X-HEEP's Verilator model built with `use_cim_gconv`, `sim/bin/Vtestharness_cim_gconv` sha256
`d8e208fad64b1767…`), with the program that will run on the board: `hopcim_cnn_nexys_15m36.elf`, sha256 `0eed3aca6f325dcf…`. The anomaly detection
program also has K = 68, DNN-S's 67 (`NET4_RESULTS.md`: the instructions around the go write are the same; likely instruction-fetch alignment, not
examined). The system simulation's log, `sim/logs/cnn_soc.uart.log`:

```
program 0eed3aca6f325dcf

HopCIM cnn: ARM CNN-S, 20 inputs, 5 layers, 490 inputs per window, 84 tiles
program: the flow's files, tiles 16a36407 params 15be7ecd desc 4a0a73ec net 2a4de3cf
loaded 84 tiles, 224 parameter entries, 5 records; 0 wrong column sums
run c0..c0: 22514..22514 cycles, predicted 22446, K 68..68; c0 0 wrong maps (CRC-32)
run c0..c1: 45590..45590 cycles, predicted 45522, K 68..68; c1 0 wrong maps (CRC-32)
run c0..d2: 45914..45914 cycles, predicted 45846, K 68..68; d2 0 wrong bytes
run c0..d3: 46016..46016 cycles, predicted 45948, K 68..68; d3 0 wrong bytes
run c0..d4: 46070..46070 cycles, predicted 46002, K 68..68; d4 0 wrong bytes
3160 checks (maps and bytes), 0 wrong; 100 runs, 0 lost results; cycles - prediction: 68..68
HopCIM cnn: -> PASS
done
```

## The board run (G7)

One run, 2026-12-18 13:14, `board/board_cnn.sh` (all five parts), nothing repeated. Bitstream `xheep_nexys_bscan_cim128kgconv.bit`, sha256
`c6e4d5bfa4123d93…`, as committed above. Logs in `planenest/hw`, each with a `.txt` copy without NUL and CR bytes and, for the programs compared line by
line, an empty `.diff`:

| Part | Program | UART log (sha256) | Result | Earlier board result |
|---|---|---|---|---|
| CNN-S (G7) | `hopcim_cnn_nexys_15m36.elf` `0eed3aca6f325dcf…`, the one of the system simulation | `hopcim_cnn_nexys_15m36_board_20261218_131418.uart.log` (`27fd31910039e8e1…`) | 3,160 checks, 0 wrong; 100 runs, K 68..68; every line equals the system simulation's | none (first run) |
| DNN-S | `hopcim_dnn_nexys_15m36.elf` `4ea4f1ec4ba51db6…` | `hopcim_dnn_nexys_15m36_board_20261218_131431.uart.log` (`2e090c424a494459…`) | 8,880 values, 0 wrong; 80 runs, K 67..67; every line equals the system simulation's | N7 (`NET4_RESULTS.md`, BT4 bitstream): the same log, byte for byte (same SHA-256) |
| Anomaly detection, three parts | `hopcim_ad_nexys_15m36.elf` | `hopcim_ad_nexys_15m36_board_20261218_131444.uart.log` (`a3eba8fe9b2c3197…`) | 33,440 values, 0 wrong; 200 runs, K 68..68; every line equals the simulation's | BT5, BT6 (`AD_BOARD_RESULTS.md`): the same |
| Keyword spotting (DS-CNN) | `hopcim_seq_dwu_nexys.elf` | `hopcim_seq_dwu_nexys_board_20261218_131505.uart.log` (`b0150b0b8bc2154d…`) | 60 of 60 runs bit-exact, 67,856..67,856 cycles; predictions = golden 20/20 | BT7: the same |
| ResNet8 | `hopcim_resnet_nexys_15m36.elf` | `hopcim_resnet_nexys_15m36_board_20261218_131614.uart.log` (`35a1b04935eb95bb…`) | 20 of 20 images bit-exact, 155,882..155,882 cycles | BT7: the same |

The keyword-spotting and ResNet8 programs predate the `done` line, so the runner waits its time limit and prints `timeout`; the script judges them by
their result lines, as in BT7. The CNN-S board log (without the simulation's first line, `program 0eed3aca6f325dcf`):

```
HopCIM cnn: ARM CNN-S, 20 inputs, 5 layers, 490 inputs per window, 84 tiles
program: the flow's files, tiles 16a36407 params 15be7ecd desc 4a0a73ec net 2a4de3cf
loaded 84 tiles, 224 parameter entries, 5 records; 0 wrong column sums
run c0..c0: 22514..22514 cycles, predicted 22446, K 68..68; c0 0 wrong maps (CRC-32)
run c0..c1: 45590..45590 cycles, predicted 45522, K 68..68; c1 0 wrong maps (CRC-32)
run c0..d2: 45914..45914 cycles, predicted 45846, K 68..68; d2 0 wrong bytes
run c0..d3: 46016..46016 cycles, predicted 45948, K 68..68; d3 0 wrong bytes
run c0..d4: 46070..46070 cycles, predicted 46002, K 68..68; d4 0 wrong bytes
3160 checks (maps and bytes), 0 wrong; 100 runs, 0 lost results; cycles - prediction: 68..68
HopCIM cnn: -> PASS
done
```

The script's verdict: `G7: every part asked for passed`.

## Files

`rtl/cim_gseq.sv` (parameter `GCONV`), `rtl/cim_endpoint.sv` (parameter `SEQ_GCONV`), `tb/tb_cim_dense.sv` (parameter `GCONV`),
`model/gen_net5_vectors.py`, `sim/run_net5_tb.sh`, `sim/net5_check.py`, `sim/run_net5_mutants.py`, `sim/run_net5_g5a.sh`; logs
`sim/logs/net5_tb.log`, `sim/logs/net5_mutants.log`, `sim/logs/net5_g5a.log`, `sim/logs/net5_regression.log`, `sim/logs/net5_g5b/`, `sim/logs/cnn_soc.uart.log`. X-HEEP: `xheep/patches/0011-*.patch` (flag `use_cim_gconv`), build
variants `gconv-256` and `sim-gconv-640`. Board: `model/gen_net5_board.py`, `sw/applications/hopcim_cnn/`, `sim/run_cnn_soc.sh`, `board/board_cnn.sh`.

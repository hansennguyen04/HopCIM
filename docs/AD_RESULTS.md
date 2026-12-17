# The third network (anomaly detection): the RTL against its frozen gates

Built 2026-12-17. Gates: [`AD_GATES.md`](AD_GATES.md), frozen at commit `cfd1a4b` before any RTL, SHA-256 in `AD_GATES.sha256`, unchanged.

**Result: all six gates pass, and the cycles were predicted exactly: 2,756 against 2,756, equal in each of the ten layers.** The RTL judged here is the first version
that was simulated. It was not changed afterwards (`sim/ad_jobs/rtl_first.sha256`).

What it shows: MLPerf Tiny's published `ad01_int8.tflite`, unchanged, runs bit-exact on the same CIM engine as the DS-CNN and ResNet8. The cycle rule frozen for
ResNet8's convolutions carried over to a network made only of fully connected layers. Evidence class: RTL simulation and out-of-context implementation. **No board run, and
no claim about power, area efficiency or speed.**

## Verdict

| Gate | Result | |
|---|---|---|
| AD1 every layer | 20 windows x 10 layers against the integer model, 10 of the windows with the accumulator value -88337: 0 errors | pass |
| AD2 every window | 48,608 real and 2,000 stress windows, 32,389,120 output values: both SHA-256 values equal the frozen ones (TensorFlow Lite Micro's outputs); 0 lost results | pass |
| AD3 cycles | **2,756 against 2,756; difference 0 in every layer**, and the same count in all 50,608 windows | pass, exact |
| AD4 existing designs | regression 68 of 68, every bench rebuilt; ResNet8 exact on 20 images in 155,814 cycles; `cim_engine.sv` and `cim_seq.sv` identical to `95ba77f`; synthesis with `SEQ_DENSE = 0`: all 26 cell counts identical before and after | pass |
| AD5 size and timing | 272 tiles on the XC7A100T, placed and routed: setup slack +32.9 ns, hold +0.051 ns. The clock constraint is 15 MHz; 15.36 MHz takes 1.6 ns of that slack | pass |
| AD6 broken variants | 5 of 5 caught; 0 bank-rewrite margin violations in the unbroken design | pass |

Since the outputs equal TensorFlow Lite Micro's in every official window, the RTL's AUC is the model's: 0.862 (unverified; target 0.85).

| Layer | d0 | d1 | d2 | d3 | d4 | d5 | d6 | d7 | d8 | d9 | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Predicted | 765 | 180 | 180 | 180 | 54 | 101 | 180 | 180 | 180 | 756 | 2,756 |
| RTL | 765 | 180 | 180 | 180 | 54 | 101 | 180 | 180 | 180 | 756 | 2,756 |

| Broken variant (AD6) | Result |
|---|---|
| a. Row tile ignored in the gather address | caught, 27,041 errors |
| b. Column counter wraps at 8 | caught, 8,491 errors |
| c. Accumulate flag dropped | caught, 28,207 errors |
| d. Parameter base of the previous layer | caught, 25,724 errors |
| e. Desktop TensorFlow Lite's multiplier in the last layer | caught: exactly 222 wrong values in 31,109,120, each off by one step |

## Size

Out of context, xc7a100t, Vivado 2024.1; endpoint with the depthwise unit and ResNet8:

| | LUT | Registers | Block RAM tiles | DSP | Setup slack at 15 MHz |
|---|---:|---:|---:|---:|---:|
| 128 tiles, dense mode off (2026-11-25 report) | 14,375 | 10,595 | 63.5 | 167 | +42.0 ns |
| 128 tiles, dense mode on | 14,495 | 10,675 | 65.5 | 168 | +42.9 ns |
| 272 tiles, dense mode on | 37,251 | 11,261 | 134 of 135 | 168 | +32.9 ns |

The dense mode itself is small: about +120 LUT and +2 block RAM tiles. The 272 tiles are the cost. Vivado rounds each weight bank up and uses 128 block RAMs for them, and it moves other
memories into LUTs to make room, so the 272-tile LUT count says nothing about the logic.

## How strong is the exact match?

- **For it:** the rule, its constants, the total, the count of every layer and the list of permitted changes were committed before the RTL, and the first RTL matched.
- **Against it:** the sequencer is not new to the rule. The two residuals (+1 per layer, +9 per run) were measured on it with ResNet8, and one author wrote the prediction
  and the RTL. The dense mode reuses the convolution's issue, requantisation and write-back, so what was tested is whether the rule holds for new shapes (10 row tiles,
  40 column tiles, one position), not for a new sequencer.

## Details the gate did not spell out

None of them changes a cycle.
1. The 2-bit bank register (0x720C) also selects the page of the parameter memory (512 entries a page) and the tile of a CPU-started pass. The gate mentions only the weights.
2. A layer with 8 inputs uses the record's existing input code 0, which means "image" in a convolution.
3. The CPU writes activations as 64-bit words: the low half is kept and the word is written with its high half.

## Errata to the gate

- **Reason for no board build.** The gate names the CPU memory (256 KiB) against the weights (266 KiB). The real limit is the FPGA's block RAM: with 272 tiles the endpoint alone takes 134 of 135.

## Bench faults found on the way

- The first run counted 200 "lost results". The RTL's lost flag was 0 in all of them: the bench read the status one cycle before the done flag is set. It now waits two cycles, as the ResNet8
  bench does. The outputs and cycles were the same before and after.

## Reproduce

```
~/venvs/kwsgate/bin/python model/gen_ad_vectors.py      # needs the recordings; stops if their hash is not the frozen one
sim/run_ad_tb.sh all                                     # AD1, AD2, AD3 (about 3 min)
python3 sim/run_ad_mutants.py                            # AD6
REBUILD=1 sim/run_all.sh                                 # AD4; ResNet8: model/gen_net2_vectors.py 20, then sim/run_net2_tb.sh 20 0
vivado -mode batch -source syn/ooc.tcl -tclargs cim_endpoint TILES=272 FE_DED=0 PDM_CLKDIV=15 SEQ_S=1 SEQ_DWU=4 SEQ_NET2=1 SEQ_DENSE=1      # AD5
```
Outputs: `sim/ad_jobs/`. The anomaly detection bench is not in `run_all.sh`, because its vectors come from recordings that are not committed (CC BY-NC-SA 4.0).

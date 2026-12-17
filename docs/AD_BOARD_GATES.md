# Third network on the board (anomaly detection, in three parts): gates

**Frozen 2026-12-18, before any build for it, approved by the student.** This file is never edited; errata go to the results file.

**Question.** Do the outputs and the cycle counts that held in RTL simulation (`AD_RESULTS.md`) also hold on the FPGA, with all three networks on
one bitstream?

`AD_GATES.md` (frozen) said "no board build". It stays as it is. This is a separate, later test with its own gates.

## 1. Why three parts

The network needs 266 weight tiles. The FPGA has block RAM for 128. So the network is cut into three parts, and the weights are replaced between them:

| Part | Layers | Tiles | Weights |
|---|---|---:|---:|
| 1 | d0 to d3 | 128 | 128 KiB |
| 2 | d4 to d8 | 58 | 58 KiB |
| 3 | d9 | 80 | 80 KiB |

The data goes through all three: the CPU keeps part 1's results and gives them to part 2, and part 2's results to part 3. The expected values are only
compared with, never used as an input.

## 2. What is built

- **Hardware:** the committed RTL of `704882a`, unchanged, with `SEQ_DENSE = 1` switched on in X-HEEP by one new patch (0010, flag `use_cim_dense`).
- **Bitstream:** the ResNet8 board build plus the dense mode: 128 tiles, 15.36 MHz, 256 KiB of CPU memory.
- **Size, expected:** 133.5 of 135 block RAM tiles (the ResNet8 build measured 131.5; the dense mode added 2 out of context). This is tight.
- **Fallback, only if it does not fit or misses timing:** 128 KiB of CPU memory, about 101.5 tiles. ResNet8's program then does not fit in the CPU memory, and
  "three networks on one bitstream" is not claimed.
- **Firmware:** one program for all three parts, sleeping during each run as the ResNet8 program does.
- **Weight loading:** the debugger writes 16 KiB at a time into CPU memory and the program copies it into the tiles. The weights cannot be read back, so after each
  load the program runs every tile once with all inputs at 1 and compares the column sums. A mismatch stops the test as a loading fault, not as a result.

## 3. Test data

The 20 named windows of `model/ad_reference.json`, 10 of them with the accumulator value -88337. Expected outputs: TensorFlow Lite Micro's for the last layer,
the integer model's for d0 to d8 (as in AD1). The windows come from the ToyCar recordings (CC BY-NC-SA 4.0), so the program and its data stay on this computer.

## 4. Prediction

Every part is run with 1, 2, ... n of its layers, and the input is written again before each run. The difference between two neighbouring runs is one layer's
cycles. Cycles from go to done, from `model/ad_prediction.json`; each run starts with the known 9 cycles for fetching its first record:

| Part 1 | d0 | to d1 | to d2 | to d3 |
|---|---:|---:|---:|---:|
| Cycles | 765 | 945 | 1,125 | **1,305** |

| Part 2 | d4 | to d5 | to d6 | to d7 | to d8 |
|---|---:|---:|---:|---:|---:|
| Cycles | 63 | 164 | 344 | 524 | **704** |

| Part 3 | d9 |
|---|---:|
| Cycles | **765** |

The three full parts add up to 2,774 = 2,756 + 2 x 9, because there are three starts instead of one.

**The CPU sees a little more:** the interrupt and the wake-up add a constant K. K was 68 for ResNet8's program. It depends on the compiled program (it was 67 once), so K
is measured in the system simulation and written down **before** the board run. The board may not be used to choose it.

## 5. Gates

| Gate | Pass when |
|---|---|
| BT1 Before the build | RTL simulation with `SEQ_DENSE = 1`: ResNet8 exact on 20 images in 155,814 cycles and the keyword network exact in 67,789. So far ResNet8 was only checked with it at 0 |
| BT2 System simulation | The same source in X-HEEP's simulator (with more CPU memory, so the weights are in the program): 2 windows exact in every layer, all ten run lengths = prediction + K. The machine code from go to interrupt is the same as in the board program |
| BT3 The test can fail | The same simulation with one weight bit flipped after the load check: reported as a failure |
| BT4 Bitstream | Fits; no failing endpoint on the 15.36 MHz system clock. The known violations to X-HEEP's unused SPI clock are reported, not counted |
| BT5 Outputs | On the board: every layer of all 20 windows, 33,440 values, 0 wrong |
| BT6 Cycles | On the board: all 200 runs (20 windows x 10 run lengths) = prediction + K, exactly, with the K of BT2 |
| BT7 Other networks | On the same bitstream, with their existing programs: keyword spotting 60 of 60 exact in 67,856 cycles, ResNet8 20 of 20 exact in 155,882. With the fallback: keyword spotting only |

## 6. Rules

- No gate is moved after a result. A miss is reported as a miss.
- If BT6 is off by the same amount in all 200 runs, K was wrong: the gate **fails**, and the layer differences are reported separately. If the differences are wrong
  too, the prediction does not hold on hardware.
- If the RTL has to change, the test stops. `AD_RESULTS.md` judged the first RTL, and a change would need its own gate.
- A loading fault, a cable fault or a timeout may be repeated. Every attempt is logged. A finished run with wrong values is a result and may not be discarded.

## 7. What may be said afterwards

**If all gates pass:** on an FPGA, one bitstream runs the three networks; every layer of the anomaly detection network gives the expected bytes on 20 windows, and takes the
number of cycles that was predicted before its RTL existed.

**Not in any case:**
- "The board runs the network in 2,756 cycles" or any latency or inferences per second: the weights are reloaded twice in between.
- AUC on the board: 20 windows are not the benchmark. The AUC of 0.862 comes from the RTL simulation's outputs (unverified).
- Power, energy, real-time use, or an advantage of CIM.
- A new blind test. The blind test was AD3; the board can only confirm it.

## 8. Order of work

1. BT1 in RTL simulation.
2. Patch 0010, firmware, BT2 and BT3. Write K into the results file and commit it.
3. Build the bitstream (35 minutes for the ResNet8 one), BT4.
4. The student runs the board: anomaly detection, keyword spotting, ResNet8.
5. Results in `AD_BOARD_RESULTS.md`.

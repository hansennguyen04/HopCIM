# The third network on the board (anomaly detection, three parts): results against the frozen gates

Gates: [`AD_BOARD_GATES.md`](AD_BOARD_GATES.md), frozen at commit `6a8b83c`, SHA-256 in `AD_BOARD_GATES.sha256`, unchanged.

**Status: all seven gates pass (BT1 to BT4 2026-12-18 before the board; BT5 to BT7 on the board 2026-12-18, first attempt, run by the student).**

## K, fixed before the bitstream was built and before any board run

**K = 68 cycles** (from the go write to the interrupt handler, beyond go to done). It is the same for all ten run lengths on all 20 windows in the system
simulation, with the program that will run on the board: `hopcim_ad_nexys_15m36.elf`, sha256 `bf951a68fb4e1a56…`. The board must therefore show:

| Part 1 | d0 | to d1 | to d2 | to d3 | Part 2 | d4 | to d5 | to d6 | to d7 | to d8 | Part 3 | d9 |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|---:|
| go to interrupt | 833 | 1,013 | 1,193 | 1,373 | | 131 | 232 | 412 | 592 | 772 | | 833 |

`board/board_ad.sh` compares the board's lines with the simulation's log (`sim/logs/ad_soc_bt2.uart.log`) and refuses a log that belongs to another program.

## Verdict

| Gate | Result | |
|---|---|---|
| BT1 other networks with `SEQ_DENSE = 1`, RTL simulation | ResNet8 exact on 20 images in 155,814 cycles, 0 margin violations; keyword network exact on 20 clips in 67,789 (`sim/logs/ad_bt1.log`) | pass |
| BT2 system simulation | 20 windows (2 were asked for), every layer: 33,440 values, 0 wrong; 200 runs, all prediction + 68 | pass |
| BT3 the test can fail | one weight bit flipped in d3 after the load check: reported as a failure, 6,870 wrong values: 9 in d3, then in every later layer | pass |
| BT4 bitstream | fits with 256 KiB of CPU memory, so the fallback is not needed: 133.5 of 135 block RAM tiles, as expected; 15.36 MHz system clock: setup slack +15.95 ns, hold +0.227 ns, 0 failing endpoints | pass |
| BT5 outputs on the board | every layer of all 20 windows: 33,440 values, 0 wrong; 0 wrong column sums in all three weight loads | pass |
| BT6 cycles on the board | all 200 runs = prediction + 68, the K of BT2: 833 / 1,013 / 1,193 / 1,373; 131 / 232 / 412 / 592 / 772; 833, every one with min = max | pass |
| BT7 other networks on the board | same bitstream, existing programs: keyword spotting 60 of 60 runs exact, 67,856 cycles in every run; ResNet8 20 of 20 images exact, 155,882 cycles in every image | pass |

## The board run (BT5 to BT7)

2026-12-18, Nexys A7, `board/board_ad.sh`, one attempt for each network, no repeats, no loading faults. Logs in `planenest/hw/`:

| Network | Program (sha256) | UART log | Result |
|---|---|---|---|
| Anomaly detection | `hopcim_ad_nexys_15m36.elf` (`bf951a68fb4e1a56…`, the program of BT2) | `hopcim_ad_nexys_15m36_board_20261218_090416.uart.log` | every line equal to `sim/logs/ad_soc_bt2.uart.log` (the `.diff` file is empty) |
| Keyword spotting | `hopcim_seq_dwu_nexys.elf` (`0e17cc74ae356206…`, unchanged since 2026-11-22) | `hopcim_seq_dwu_nexys_board_20261218_090436.uart.log` | 60 runs bit-exact, 67,856..67,856; predictions = golden 20/20 |
| ResNet8 | `hopcim_resnet_nexys_15m36.elf` (`516701d952c5489f…`, as in `NET2_RESULTS.md`) | `hopcim_resnet_nexys_15m36_board_20261218_090546.uart.log` | 20 images bit-exact, 155,882..155,882 |

All three programmed `xheep_nexys_bscan_cim128kad.bit` (sha256 `f73653da787d77cd…`, the bitstream of BT4). The GDB log shows all 17 weight chunks restored, each one
after the program had asked for that chunk number. The keyword-spotting and ResNet8 numbers are the same as on their own bitstreams (2026-11-23 and 2026-11-26).

**What may now be said (gate section 7):** on an FPGA, one bitstream runs the three networks; every layer of the anomaly detection network gives the expected bytes
on 20 windows, and takes the number of cycles that was predicted before its RTL existed.

**Still not to be said:** a board latency or inferences per second for anomaly detection (the weights are reloaded twice in between), AUC on the board, power or energy,
real-time use, an advantage of CIM, or a new blind test (the blind test was AD3; the board confirms it).

## The bitstream (BT4)

`xheep_nexys_bscan_cim128kad.bit`, sha256 `f73653da787d77cd…`, built in 39 minutes from a tree made by `xheep/setup.sh`.

| | LUT | Registers | Block RAM tiles | DSP | Setup slack, system clock |
|---|---:|---:|---:|---:|---:|
| ResNet8 bitstream (2026-11-25) | 50,946 | 45,075 | 131.5 | 168 | +15.95 ns |
| With the dense mode | 51,086 (80.6 %) | 45,159 | 133.5 (98.9 %) | 169 | +15.95 ns |

Not counted by the gate, but reported: Vivado's design-wide summary is not met, -12.313 ns setup (64 endpoints) and -0.395 ns hold (7 endpoints). All are on the crossing to X-HEEP's stock,
unused SPI-slave clock, as in the earlier bitstreams (ResNet8's: -12.322 ns, 64, and -0.868 ns, 9).

## What BT3 adds

BT3 shows that the parts are really chained: d3's 9 wrong bytes reach d4 to d9 although the weights of parts 2 and 3 are correct.

## Choices the gate left open

1. **Same program file in the simulator and on the board.** The gate asks for the same source and the same machine code from go to interrupt. Here it is one file. The simulator's memory
   image differs in three configuration words (where the weights lie, the UART speed, the fault switch) and in the weights themselves, placed above the board's 256 KiB (`model/gen_ad_board.py sim`).
2. **The simulator has 640 KiB of CPU memory** (`configs/kws_sim_640k.py`, patch 0010); its first 256 KiB are the board's configuration.
3. **The expected bytes of the last layer** were compared with TensorFlow Lite Micro itself when the data was generated: equal on all 20 windows.
4. **The weight loading was rehearsed** with GDB's built-in simulator: 17 chunks, all intact and in order. This found an error in the first version of the GDB commands.

## Reproduce

```bash
~/venvs/kwsgate/bin/python model/gen_ad_vectors.py && ~/venvs/kwsgate/bin/python model/gen_ad_board.py     # needs the 248 ToyCar recordings
sim/run_ad_bt1.sh                                                                # BT1
xheep/setup.sh <board tree> configs/kws_nexys_256k.py; xheep/setup.sh <sim tree> configs/kws_sim_640k.py
xheep/build.sh <board tree> app hopcim_ad_nexys_15m36 hopcim_ad -DREFERENCE_CLOCK_Hz=15360000
OUT=$PWD/sim/bin xheep/build.sh <sim tree> sim-ad-640 && sim/run_ad_soc.sh        # BT2, BT3
xheep/build.sh <board tree> ad-256                                               # BT4
board/board_ad.sh                                                                # BT5 to BT7, on the board
```

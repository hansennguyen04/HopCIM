# The third network on the board (anomaly detection, three parts): results against the frozen gates

Gates: [`AD_BOARD_GATES.md`](AD_BOARD_GATES.md), frozen at commit `6a8b83c`, SHA-256 in `AD_BOARD_GATES.sha256`, unchanged.

**Status: BT1 to BT3 pass. The bitstream (BT4) and the board runs (BT5 to BT7) are still to do.**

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
| BT4 bitstream | | to do |
| BT5 outputs on the board | | to do |
| BT6 cycles on the board | | to do |
| BT7 other networks on the board | | to do |

BT3 also shows that the parts are really chained: d3's 9 wrong bytes reach d4 to d9 although the weights of parts 2 and 3 are correct.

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

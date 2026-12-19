# The cycle rule on every layer shape: gates

**Frozen 2026-12-19, approved by the student, before any new shape was run on the RTL.** This file is frozen (SHA-256 in `SWEEP_GATES.sha256`) and never
edited; errata go to `SWEEP_RESULTS.md`. Simulation only: no RTL change, no board.

**Question.** The frozen cycle rule was exact on every layer of three networks in `cim_gseq`'s dense and general convolution modes (19 layers). Is it exact on
**every shape those two modes accept**, or did the networks happen to use easy ones?

**Why it matters.** "Matched on five networks" is a list of examples. If this passes, the statement is about the hardware: five latencies and one write per cycle
(`SEQ_SPEC.md` §6) fix the cycle count of every layer it can run.

## 0. Known before this gate (disclosed, not counted as findings)

- The rule, the RTL and this sweep have the same author, who has read the RTL. No failure is expected.
- The bench (`tb/indep/tb_gseq_x.sv`: the sequencer and the engine, without the system around them) was checked on 2026-12-19 on the three networks whose results
  were already known. CNN-S 46,002, DNN-S 990 and anomaly detection 2,756 cycles, every layer equal, 0 wrong bytes.
- On paper only: the port-level contract of `SEQ_SPEC.md` §6, computed by a separate function, gives the rule's count on all 10,260 programs below. The
  bank-reuse number never changes a count: any value from 3 to 8 gives the same cycles.

## 1. What is tested

**Rule:** `net5`, unchanged since `564b986`: `ad_sched.gseq_cycles` (`cfd1a4b`), + 1 per layer, + 9 for a run's first. **RTL:** `rtl/cim_gseq.sv`
(SHA-256 `f01dc9869e7459ec…`, the version of `NET5_RESULTS.md`) and `rtl/cim_engine.sv`, with 512 tiles in simulation (the board has 128), so that the record
format is the limit, not the tile count.

**What sets a layer's timing:** the words each row tile gathers, the row tiles R, the column tiles C and the number of positions. The list is every combination
a record can encode, apart from the number of positions, which is sampled:

| Set | Content | Programs |
|---|---|---:|
| General convolution | all 957 shapes: 5 input formats × 1 to 64 taps × C = 1, 2, 4, with R ≤ 63; each at 1, 2 and 3 positions and at its largest map (up to 1,024) | 3,828 |
| Dense | all 6,032 shapes: R 1 to 63 × C 1 to 63 with R × C ≤ 512, at each of the 4 word codes | 6,032 |
| Random programs | 2 to 15 layers of both kinds, 3,365 layers, for the boundaries between layers | 400 |

165 of the 957 convolution shapes are paced by the gather (more than 9 words in a row tile); before this, one layer was (CNN-S's c0). Kernel shape, strides, map shape,
banks, tile and parameter bases, zero points and activation are drawn at random (seed 20261219). Weights, biases, multipliers, shifts and inputs are
random, in two data sets (seeds 1 and 2).

**Predictions, fixed now:** `model/sweep_prediction.json`: programs SHA-256 `3e2704a5df4b1be0…`, predicted cycles SHA-256 `20d2c65b7134b6df…`. `model/gseq_sweep.py` writes
the programs and checks the results.

## 2. Gates

| | Gate | Pass |
|---|---|---|
| W1 | Outputs | every byte every layer stores equals the program model (`model/gseq_program_model.py`), both data sets; no pass started early, no input row overwritten while read |
| W2 | Cycles, single layers | all 9,860 programs, both data sets: difference 0 |
| W3 | Cycles, programs of several layers | all 3,365 layer ends, both data sets: difference 0 |
| W4 | The test can fail | six broken variants of the RTL, each caught: (a) one idle cycle after every vector in the general mode, (b) the same in the dense mode, (c) a bank is refilled only 12 cycles after its pass started, (d) a pass starts one cycle late, (e) a layer ends one cycle late: these by W2 or W3; (f) taps restart at every row tile: by W1 |

## 3. Rules

- No shape is removed and no gate moves after a result. A shape that differs is listed with its cause.
- Neither the rule nor the RTL is changed to make a shape pass. If a defect is found in the RTL, it is reported first, and a fix is a separate piece of work.
- A fault of the bench or of the test data may be fixed and is reported; everything is then run again.
- Time box: 2027-01-15.

## 4. What may be said afterwards

| Result | Allowed |
|---|---|
| W1 to W4 pass | "In RTL simulation, one write per cycle and five latencies predict the cycle count of every layer shape the sequencer's dense and general convolution modes accept (957 convolution shapes at four map sizes, 6,032 dense shapes) and of 400 random programs, with no error" |
| W2 or W3 fails on some shapes | the share that is exact, the largest error, and why |

**Always said with it:** same author for the rule and the RTL; the number of positions is sampled, not covered; the sequencer's older modes (ResNet8's convolution, addition,
pooling) and the keyword-spotting sequencer are not in the sweep.

**Not claimed:** that the rule predicts hardware built by someone else (that is `INDEP_GATES.md`); anything about power, accuracy or speed; "first".

## 5. Order of work

1. Approval; freeze and commit this file with `model/gseq_sweep.py`, `model/sweep_prediction.json`, `tb/indep/`, `sim/run_gseq_x.sh`.
2. Write the test data, run both data sets, check (a few hundred million simulated cycles; the simulator does about 0.4 million per second on this machine).
3. The broken variants.
4. `SWEEP_RESULTS.md`.

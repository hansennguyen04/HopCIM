# The keyword-spotting sequencer under the proof: plan

**Approved by the student on 2026-12-20 and fixed by this commit, before the first proof run.** Corrections go to `FORMAL_SEQ_RESULTS.md`. No RTL change, no board.

**Goal.** Put `cim_seq`, the sequencer of the keyword-spotting network (DS-CNN), under the cycle proof. Then **all five networks are covered, and both sequencers.**

`cim_gseq` runs programs, so its proof covers every legal program. `cim_seq` runs one fixed network, so its proof covers something else: **every input** (audio, weights, parameters) and every run setting.

## 1. The formulas

| Part of a run | Cycles | In the DS-CNN |
|---|---|---|
| Layer on the CIM engine | (n − 1) × 9 + w + **22** + ⌈r / 2⌉ | first convolution and 4 pointwise layers: 4,531 each; final layer: 92 |
| Depthwise layer on the digital unit | (n − 1) × 9 + w + **9** + ⌈r / 2⌉ | 4 layers: 11,260 each |
| Window path: loudness and features before the network | 70 + 41 × f + 94 × rows | 205 for a typical decision, at most 4,717 |

`n`: passes; `w`: input words of one vector; `r`: results of the last pass; `f`: 1 if a new audio frame arrived, else 0; `rows`: feature rows computed (0, 1 or 49).

A run takes 1 cycle plus its parts. The network alone: 1 + 67,787. The 67,789 in our other documents also counts the interrupt register.

## 2. Why this makes the paper stronger

| Today | After this step |
|---|---|
| 4 of 5 networks under the proof | **All five,** three of them complete MLPerf Tiny networks. ARM's DS-CNN-S runs on this sequencer too, so it is covered as well |
| A formula for one sequencer | **One form for both:** (n − 1) × pace + w + c + ⌈r / 2⌉, with c = 29 for `cim_gseq`, 22 and 9 here. The 37 of the earlier formula is 29 + 8 |
| "Same cycles on 4,890 clips" is a test | **Proved for every possible input.** The audio can change the time in one place only: whether the loudest sample of the last second changed |
| Longest decision known from simulation | **A proved limit for this sequencer:** 1 + 72,504 cycles, 89 % of a 20-ms hop at 4.096 MHz (the front-end's own work comes on top and is not proved) |
| One method of proof | **Two independent methods** that must give the same numbers (section 4) |

## 3. What is already known

Found on 2026-12-20 while preparing this plan:

- The formulas give the cycles of 52 simulated runs with random data: 16 stop settings and 10 window-path runs, on the default design and on the older one without the digital unit. No difference.
- They give the prediction that was frozen before the digital unit's RTL (`95b8cf8`), in every layer. Its first layer includes the 2 cycles for start and interrupt. So the layer counts were predicted first; **the short formula is new.**
- **The window path's constants (70, 41, 94) were read from the finished RTL.** For them the paper says "proved", not "predicted first".
- The proof tools read `cim_seq.sv` without errors. Nothing was proved yet.

A pass is expected. The proof is what is new.

## 4. What will be proved

The model is the unmodified `cim_seq.sv`, built as in the bitstream that runs the five networks, beside the unmodified `cim_engine.sv` with 128 tiles.

**Theorem 1 (every cycle).** Every engine input write, every pass start (engine and digital unit), `busy_o` and `done_o` come exactly in the cycle that a small timing contract says. No result is lost, and no input is overwritten before it has been used. The digital unit
always multiplies with the weights of the right layer, group and tap, and always hands over the sums of the right vector.

**Theorem 2 (totals).** Every run takes exactly 1 + the sum of its parts from section 1.

**Theorem 3 (the data does not matter).** Take two copies of the hardware with different audio, features, weights, parameters and histories. Start them in the same cycle with the same settings. As long as both find the same answer to "did the loudest
sample change?", their writes, pass starts, `busy_o` and `done_o` are equal in every cycle.

Theorem 3 gives a second way to the totals that uses neither the contract nor the formulas: simulate one run per setting, and the theorem carries its count over to every input.

**Assumptions: only two.** The hardware is reset once at the beginning, and the power domains are on (as in every build without the power-gating option). There is no such thing as an illegal input here: a start during a run is ignored by the hardware, and every weight, parameter, setting
and sample value is allowed. All theorems hold for any number of runs.

## 5. Gates

| | Gate | Pass |
|---|---|---|
| Q1 | Every cycle | Theorem 1 proved for an unlimited number of cycles and runs, with no other assumption |
| Q2 | Totals | Theorem 2 proved in the same model, for all 16 stop settings, with and without the window path |
| Q3 | Second solver | Q1 and Q2 again with different solvers |
| Q4 | Second method | Theorem 3 proved; one simulated run for each of the 84 settings gives the same count as the formulas |
| Q5 | The frozen prediction | the formulas give all ten layer counts of `model/dwu_prediction.json` |
| Q6 | The proof can fail | each of the nine changes below is caught; the unchanged design gives no alarm |
| Q7 | The real network | with the checker added to the two existing benches: 20 clips through the network and 150 hops of streamed audio, no alarm, every output right |

**The nine changes of Q6.** Their effect on the totals was simulated or worked out in advance; whether the checks catch them was not tried:

| | Change | What it alters |
|---|---|---|
| 1 | formula with 23 for 22 | every layer on the engine |
| 2 | formula with the engine's constant for the digital unit | the 4 depthwise layers |
| 3 | formula with 16 results for the final layer instead of 12 | the final layer, by 2 |
| 4 | formula with 95 cycles per feature row | every run that computes features |
| 5 | RTL: one idle cycle after every input vector | the 4 depthwise layers, 4,996 cycles in all |
| 6 | RTL: an input bank is released 4 cycles too early | **no total** |
| 7 | RTL: the unit's next weights are loaded one vector too early | **no total** |
| 8 | RTL: the unit hands over the sums of the other bank | **no total** |
| 9 | RTL: the loudness step ends early when the window is silent | **only silent windows.** Theorem 3 must catch it too |

## 6. Rules

- A counterexample is reported first, with its cause. RTL and formulas stay as they are.
- A bounded result is called bounded, never "proved".
- If the window path cannot be completed, the network is still reported, and the results file says what is missing. The DS-CNN counts as "under the proof" only if Q1 and Q2 pass for the whole network.
- If an assumption has to be added, the results file lists it with the counterexample that forced it.
- New files only, in `formal/`. The files of the three earlier proofs stay as they are.
- **The labmate does not get this plan or any of its numbers** before handing over their module.

## 7. What may be said if Q1 to Q7 pass

> A machine-checked proof gives the exact cycle count of everything that both sequencers can run, for any data. It covers all five published networks, among them MLPerf Tiny's keyword spotting, ResNet8 and anomaly detection. For keyword spotting, the audio can change the time of a decision in one
> place only, and the longest decision is known exactly.

With it, in two sentences: it is a proof about the RTL, written by the same authors, for the default design; the audio front-end, the bus interface and the other builds are not covered. The window path's constants were read from the finished RTL.

## 8. What follows

No sequencer is left after this one. The next step is the paper itself, starting with its section on timing.

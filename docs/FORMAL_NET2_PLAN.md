# Putting ResNet8 under the proof: plan

**Approved by the student on 2026-12-20 and fixed by this commit, before the first proof run.** Corrections go to `FORMAL_NET2_RESULTS.md`. No RTL change, no board.

**Goal.** Extend the cycle proof (`FORMAL_COUNT_RESULTS.md`) from two of the sequencer's modes to **all of them**: ResNet8's convolutions, residual additions, pooling and final layer.

| Operation | Cycles | Legal shapes |
|---|---|---:|
| Any convolution or dense layer, old or new mode | **(n − 1) × max(9, w) + w + 37** (the formula already proved) | 1,557,284 + **96** |
| Residual addition of two H × H × C maps | H² × C / 2 + 14 | **7** |
| Average pooling, 8 × 8 × 64 | 526 | **1** |
| Final layer, 64 → 10 | 42 (the formula less 3: 5 result pairs instead of 8) | **1** |

As before, the first operation of a run takes 9 more. `n` is the number of passes, `w` the input words of the first pass.

## 1. Why this makes the paper stronger

| Today | After this step |
|---|---|
| 3 of our 5 networks are under the proof, 19 layers | **4 of 5 networks, 33 operations,** two of them complete MLPerf Tiny networks (anomaly detection, ResNet8) |
| ResNet8 is our weak row: 3 cycles off in total, single operations by up to 10 | **Exact: 155,814 cycles, operation by operation,** proved for every input image |
| The proof covers two modes of the sequencer | It covers **the whole sequencer:** every mode, mixed in any order |
| Plain layer-by-layer networks | A network with **residual connections,** the most common structure in image networks |

## 2. What is already known

Found on 2026-12-20 while preparing this plan, from numbers that existed before:

- The four formulas give all 14 counts measured on ResNet8's RTL, and their sum, 155,814.
- The cycle rule frozen before ResNet8's RTL, with the two corrections frozen later (1 cycle per layer, 9 per run), equals the formula on all 96 convolution shapes.
- **The constants of the last three rows (14, 526, 42) come from the finished RTL.** The prediction made before it was 2 cycles too high per addition and 9 too high for the final layer. So for these three operations the
  paper says "proved", not "predicted first".

A pass is expected. The proof is what is new.

## 3. What will be proved

**Theorem 1 (every cycle).** For the unmodified `cim_gseq.sv`, built with all its modes as in the bitstream that runs the five networks, beside the unmodified `cim_engine.sv`: every engine input write, every pass start, `busy_o` and `done_o` come exactly in the cycle that the timing contract says. No
result is lost, and no input row is overwritten before the engine has read it.

**Theorem 2 (totals).** A run takes exactly 9 + the sum of its operations' cycles from the table.

Both for any program of 1 to 15 legal records, all modes mixed in any order, any data, any number of runs.

**A legal record** is a dense or general layer as before (E3 to E5 of `FORMAL_PLAN.md`), or one of these:

| | Legal |
|---|---|
| E6, older convolution | 1 × 1 or 3 × 3; stride 1 or 2; map 8, 16 or 32; 16, 32 or 64 input channels, or the 3-channel image with 3 × 3; 16, 32 or 64 output channels; both maps fit their memory bank; row and column tiles as the shape needs |
| E7, addition | map 8, 16 or 32; 16, 32 or 64 channels; fits its bank |
| E8, pooling | 8 × 8 × 64, the only shape the hardware has |
| E9, final layer | 64 inputs, up to 10 outputs, one tile |

**How.** The contract machine gets the older modes, in a new file. An operation without engine passes is a fixed wait in the contract. The method is that of the last proof: small statements, each proved from a short list of facts.

## 4. Gates

| | Gate | Pass |
|---|---|---|
| R1 | Every cycle | Theorem 1 proved for an unlimited number of cycles and runs, for 128 and 512 tiles, with no assumption beyond E1 to E9 |
| R2 | Totals | Theorem 2 proved in the same model |
| R3 | Second solver | R1 and R2 again with a different solver, for 128 tiles |
| R4 | Old contract unchanged | on dense and general programs, the new contract machine is proved equal to the frozen `contract.sv` in every cycle |
| R5 | The compiler's numbers | passes, words and cycles computed by the Python model equal the checker's for all 105 new shapes; the formulas give ResNet8's 14 measured counts |
| R6 | The proof can fail | each of the nine changes below is caught on ResNet8's real program, with the checker beside the changed design in RTL simulation; the unchanged design gives no alarm |
| R7 | Not empty | ResNet8's real program meets every assumption and the checker counts 155,814 on 4 images; the prover itself finds a finished run that mixes an old mode with a new one |

**The nine changes of R6.** All are visible in ResNet8, checked on paper in advance:

| | Change | What it alters |
|---|---|---|
| 1 | formula with + 36 for + 37 | every convolution |
| 2 | formula with the last pass's `w` | 28 of the 96 convolution shapes, among them ResNet8's second layer |
| 3 | final layer with the general formula (45) | the final layer |
| 4 | addition with + 13 | every addition |
| 5 | RTL: one idle cycle after every vector in the older mode | the first layer (9 words per pass) |
| 6 | RTL: the last row tile always reads a full tile | **no total at all:** only the check of every cycle can see it |
| 7 | RTL: the final layer converts 8 result pairs instead of 5 | the final layer, by 3 |
| 8 | RTL: an addition ends one cycle later | every addition |
| 9 | RTL: pooling ends one cycle later | pooling |

## 5. Rules

- A counterexample with legal records is reported first, with its cause. RTL and formulas stay as they are.
- A bounded result is called bounded, never "proved".
- If one kind of operation cannot be completed, the others are still reported, and the results file names the one that is missing. ResNet8 counts as "under the proof" only if R1 and R2 pass for all four kinds.
- If an assumption has to be added or narrowed, the results file lists it with the counterexample that forced it.
- New files only, in `formal/`. The files of the two earlier proofs stay as they are. `contract.sv` is frozen for the labmate test.
- **The labmate does not get this plan or any of its numbers** before handing over their module.

## 6. What may be said if R1 to R7 pass

> A machine-checked proof gives the exact cycle count of every program that the sequencer accepts, in all of its modes and for any data. It covers four published networks, among them MLPerf Tiny's ResNet8 (155,814 cycles) and
> anomaly detection (2,756).

With it, in two sentences: it is a proof about the RTL, written by the same authors, and it does not cover the keyword-spotting network's own sequencer. The constants for additions, pooling and the final layer were read from the finished RTL.

## 7. What follows

The keyword-spotting sequencer (`cim_seq`), with its own plan. With it, all five networks would be under the proof.

# ResNet8 under the proof: results

Plan: [`FORMAL_NET2_PLAN.md`](FORMAL_NET2_PLAN.md), fixed by commit `5299d86` before the first proof run, unchanged since. Log: `sim/logs/formal_net2.log`.

**Status, 2026-12-20: R1 to R7 pass.** The proof now covers **every mode of the sequencer**. For every legal program, all modes mixed in any order, any data and any number of runs, the RTL takes exactly 9 cycles plus the sum of:

| Operation | Cycles | Legal shapes |
|---|---|---:|
| Any convolution or dense layer | **(n − 1) × max(9, w) + w + 37** | 1,557,380 |
| Residual addition of two H × H × C maps | H² × C / 2 + 14 | 7 |
| Average pooling, 8 × 8 × 64 | 526 | 1 |
| Final layer, 64 → 10 | 42 | 1 |

`n`: passes (positions × column tiles × row tiles); `w`: input words of the first pass.

**ResNet8 is exact: 155,814 cycles, operation by operation,** proved for every input image.

**Since 2026-12-21 the keyword-spotting sequencer is covered too:** [`FORMAL_SEQ_RESULTS.md`](FORMAL_SEQ_RESULTS.md).

## 1. Gates

| | Gate | Result |
|---|---|---|
| R1 | Every cycle | **PASS.** Every engine write, every pass start, `busy_o` and `done_o` come in the cycle that the contract says; no result is lost and no input row overwritten. Proved for an unlimited number of cycles and runs, for 128 tiles (as on the board) and 512. E1 to E9 are the only assumptions; none was added |
| R2 | Totals | **PASS.** Proved in the same model, on the RTL's own `busy_o` and `done_o`: 1,554 statements in all for R1 and R2, all proved (bitwuzla) |
| R3 | Second solver | **PASS.** All 1,554 proved again for 128 tiles: the totals by yices, the every-cycle part by z3 |
| R4 | Old contract unchanged | **PASS.** On dense and general programs the new contract machine equals the frozen `contract.sv` in every cycle (bitwuzla and z3) |
| R5 | The compiler's numbers | **PASS.** 0 differences in passes, words and cycles on the 105 new shapes (additions and pooling have no passes, so only their cycles are compared), and 0 on the 1,557,284 older ones. The formulas give ResNet8's 14 measured counts. The checker accepts exactly the plan's 96 convolutions and 7 additions, no more |
| R6 | The proof can fail | **PASS.** All nine changes are caught (below); no alarm on the unchanged design |
| R7 | Not empty | **PASS.** ResNet8's real program meets every assumption, and the checker counts 155,814 on 4 images with every output correct. The prover finds a finished run of a 1 × 1 convolution of ResNet8's mode followed by a dense layer: 221 cycles, as the formula gives by hand (9 + 174 + 38) |

| Change (R6) | What catches it | Operations finished before it |
|---|---|---:|
| 1 formula with + 36 for + 37 | total | 14 of 14 |
| 2 formula with the last pass's `w` | total | 14 |
| 3 final layer with the general formula (45) | total | 14 |
| 4 addition with + 13 | total | 14 |
| 5 RTL: one idle cycle after every vector | an engine write in the wrong cycle | 0 |
| 6 RTL: the last row tile always reads a full tile | an engine write in the wrong cycle | 1 |
| 7 RTL: the final layer converts 8 result pairs, not 5 | `busy_o` falls in the wrong cycle | 14 |
| 8 RTL: an addition ends one cycle later | an engine write in the wrong cycle | 4 |
| 9 RTL: pooling ends one cycle later | an engine write in the wrong cycle | 13 |

**Change 6 shows why every cycle is checked.** With it, the total is still 155,814 and all outputs are still correct. Only the statement about every cycle sees it.

RTL as in the earlier proofs: `f01dc9869e7459ec…` (sequencer), `a03ca16a2e1c76cc…` (engine). Tools: OSS CAD Suite 2026-12-18 (Yosys 0.72+30), Verilator 5.040.

## 2. What it adds

- **The whole sequencer is covered,** not two of its modes. No legal program of any mode can take a cycle more or less than the formula, lose a result, or hang.
- **Four of our five networks are under the proof, 33 operations:** ResNet8 (14), CNN-S, DNN-S and anomaly detection (19 together). ResNet8 and anomaly detection are complete MLPerf Tiny networks.
- **One formula was enough.** The line proved for the dense and general modes holds unchanged for ResNet8's convolutions. Additions, pooling and the final layer add one constant each.
- **A network with residual connections is covered,** the most common structure in image networks.

## 3. What may be said

> A machine-checked proof gives the exact cycle count of every program that the sequencer accepts, in all of its modes and for any data. It covers four published networks, among them MLPerf Tiny's ResNet8 (155,814 cycles) and
> anomaly detection (2,756).

With it, in two sentences: it is a proof about the RTL, written by the same authors, and it does not cover the keyword-spotting network's own sequencer. The constants for additions, pooling and the final layer were read from the
finished RTL.

## 4. Disclosures

- The outcome was expected: section 2 of the plan lists the comparisons made before it. For additions, pooling and the final layer, say "proved", not "predicted first".
- The gates were tried one by one while the files were written. The log is one run of all seven from scratch, with the final files (61 minutes).
- **The second solver is two solvers,** one per theorem. yices was also tried on the every-cycle part and stopped unfinished after 14 minutes. No solver found anything false in the final statements.
- Each statement about totals is proved from a short list of facts (`formal/net2_lists.json`), found with bitwuzla. A list is only a hint: with too few facts a proof fails, and it can never make a false statement pass.
- The helper statements were written by hand with AI help. They do not need to be trusted, because all of them are proved.
- The checker does not compare an older convolution's output-channel field with its column tiles. That field does not affect the timing, so the proof holds for any value of it.
- One edit is outside `formal/`: `model/hopcim_flow.py` has a new rule, "proved", with the RTL's constants. The default rule and every earlier prediction are unchanged.
- The prover's search in R7 was restricted to one run of two stored records and to the steps around the expected end. The proof has no such restriction.

## 5. Reproduce

```
formal/prove_net2.sh <out> ["R1 R4"]      # all seven gates: about an hour, 4 processes; OSS_CAD=<folder of the OSS CAD Suite>
```

Files in `formal/`: `contract_all.sv` (contract machine, every mode), `gseq_formal_all.sv` (Theorem 1), `count_all.sv` (formulas, Theorem 2), `count_top_all.sv` (the models), `net2_induct.py`, `net2_lists.json`, `net2_formula.py`,
`tb_formula_all.sv` (R5), `net2_changes.py`, `tb_all.sv` (R6, R7).

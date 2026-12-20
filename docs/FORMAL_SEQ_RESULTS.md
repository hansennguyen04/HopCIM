# The keyword-spotting sequencer under the proof: results

Plan: [`FORMAL_SEQ_PLAN.md`](FORMAL_SEQ_PLAN.md), fixed by commit `5cdc79f` before the first proof run, unchanged since. Log: `sim/logs/formal_seq.log`.

**Status, 2026-12-21: Q1 to Q7 pass. All five networks and both sequencers are now under the proof.** For every audio input, every set of weights and parameters, every run setting and any number of runs, a run of the
keyword-spotting sequencer takes exactly 1 cycle plus the sum of:

| Part of a run | Cycles | In the DS-CNN |
|---|---|---|
| Layer on the CIM engine | **(n − 1) × 9 + w + 22 + ⌈r / 2⌉** | first convolution and 4 pointwise layers: 4,531 each; final layer: 92 |
| Depthwise layer on the digital unit | **(n − 1) × 9 + w + 9 + ⌈r / 2⌉** | 4 layers: 11,260 each |
| Window path (loudness and features) | **70 + 41 × f + 94 × rows** | 70 to 4,717 |

`n`: passes; `w`: input words of one vector; `r`: results of the last pass; `f`: 1 if a new audio frame arrived; `rows`: feature rows computed (0, 1 or 49).

- **The network alone: 67,788 cycles,** the same for every input.
- **The audio can change the time in one place only:** whether the loudest sample of the last second changed.
- **The longest possible run is 72,505 cycles,** 89 % of a 20-ms hop at 4.096 MHz.

## 1. Gates

| | Gate | Result |
|---|---|---|
| Q1 | Every cycle | **PASS.** Every engine write (cycle, bank, row), every pass start on the engine and on the digital unit, `busy_o` and `done_o` come in the cycle that the contract says. No result is lost, no input is overwritten before use, and the unit always uses the right weights and hands over the right sums. Proved for an unlimited number of cycles and runs, for 128 tiles and 512. The two assumptions of the plan were enough |
| Q2 | Totals | **PASS.** Proved in the same model: 311 statements in all for Q1 and Q2 (bitwuzla) |
| Q3 | Second solver | **PASS.** All 311 proved again by yices and by z3, for 128 tiles |
| Q4 | Second method | **PASS.** Theorem 3 proved (795 statements): by three solvers for 128 tiles, by bitwuzla also for 512. One simulated run for each of the 84 settings gives the count of the formulas, 84 of 84 |
| Q5 | The frozen prediction | **PASS.** All ten layer counts equal |
| Q6 | The proof can fail | **PASS, after the checker was strengthened** (section 2). All nine changes are caught in simulation and make the proof fail; no alarm on the unchanged design |
| Q7 | The real network | **PASS.** The two existing benches with the checker added: 253 runs, 10.2 million cycles, no alarm, every output right. 20 clips through the network, 150 hops of streamed audio |

| Change (Q6) | Caught by | Totals changed |
|---|---|---|
| 1 formula with 23 for 22 | total | |
| 2 formula with the engine's constant for the unit | total | |
| 3 formula with 16 results for the final layer | total | |
| 4 formula with 95 cycles per feature row | total | |
| 5 RTL: one idle cycle after every input vector | an engine write in the wrong cycle | 75 of 84 |
| 6 RTL: an input bank is released 4 cycles too early | an engine write in the wrong cycle | **none** |
| 7 RTL: the unit's next weights are loaded one vector too early | the wrong weights are used | **none** |
| 8 RTL: the unit hands over the sums of the other bank | the sums are not those of the pass | **none** |
| 9 RTL: the loudness step ends early when the window is silent | a write in the wrong cycle; Theorem 3 too | none without a silent window |

**Four of the five RTL faults leave every usual total unchanged.** A cycle count alone, even an exact one, would not have shown them.

**Change 9 against Theorem 3:** the prover finds the fault by itself, 58 cycles after the reset. It starts two copies together. One hears silence (loudest sample 0), the other a loudest sample of 2, and the silent one leaves the loudness step early.

## 2. What the first run of Q6 found

**Change 8 was not caught at first.** The checker followed which bank the unit names, but not the sums it hands over. With change 8 the unit names the right bank and reads the other one, so the proof passed on a wrong RTL.

This was a gap in the checker, not in the RTL. Three things were done, and then every gate was run again from scratch:

- **The checker now compares values.** It reads the weights from the store itself, forms its own sums of the 9 products, and every sum handed over must equal them.
- **"No result is lost" got its own count.** Before, it only read the RTL's error flag.
- **Two extra changes** of the same kind were added to the script: the unit uses the weights of the neighbouring tap, and the last of an odd number of results is dropped. Neither changes a total. Both are caught.

The plan's gates and its nine changes are as frozen.

## 3. What it adds

- **All five networks are covered: 43 operations, three complete MLPerf Tiny networks** (keyword spotting, ResNet8, anomaly detection). ARM's DS-CNN-S runs on this sequencer too.
- **One form for both sequencers:** (n − 1) × pace + w + c + ⌈r / 2⌉, with c = 29 for `cim_gseq`, 22 and 9 here. The 37 of the earlier formula is 29 + 8.
- **"Same cycles on 4,890 clips" is now a fact about every possible input,** not a test.
- **Two independent methods agree.** Theorem 3 uses neither the contract nor the formulas: it says that two runs with the same settings and the same answer about the loudest sample are equal in every cycle. With it, 84 simulated runs stand for all runs.

## 4. What may be said

> A machine-checked proof gives the exact cycle count of everything that both sequencers can run, for any data. It covers all five published networks, among them MLPerf Tiny's keyword spotting, ResNet8 and anomaly detection. For keyword spotting, the audio can change the time of a decision in one
> place only, and the longest decision is known exactly.

With it, in two sentences: it is a proof about the RTL, written by the same authors, for the default design; the audio front-end, the bus interface and the other builds are not covered. The window path's constants were read from the finished RTL.

## 5. Disclosures

- The outcome was expected: section 3 of the plan lists what was known before. The layer counts were predicted before the unit's RTL (`95b8cf8`). The short formula, and the window path's 70, 41 and 94, came afterwards: say "proved", not "predicted first".
- **In the model, the engine works for the sequencer alone.** In the chip the CPU can use it too, between runs. The bus interface holds a start until the engine is free; that part is tested, not proved.
- The proof covers which weights are used, how they are summed and when everything happens. That every output value is right is shown by the benches (Q7 and the 4,890-clip run), not by this proof.
- The helper statements were written by hand with AI help. They do not need to be trusted, because all of them are proved.
- One statement of the contract machine had to be written differently for the simulator: Verilator 5.040 orders inlined functions wrongly inside a clocked block (its "reorder" step). This affected only the checker in simulation, never the RTL or the proof.
- The gates were tried one by one while the files were written. The log is one run of all seven from scratch, with the final files (24 minutes).

RTL unchanged: `87bf4714806f41b6…` (sequencer), `a03ca16a2e1c76cc…` (engine). Tools: OSS CAD Suite 2026-12-18 (Yosys 0.72+30), Verilator 5.040.

## 6. Reproduce

```
formal/prove_seq.sh <out> ["Q1 Q4"]      # all seven gates: about 25 minutes, 4 processes; OSS_CAD=<folder of the OSS CAD Suite>
```

Files in `formal/`: `contract_seq.sv` (contract machine), `seq_check.sv` (Theorems 1 and 2, formulas), `seq_formal.sv` (the model and its helper statements), `seq_pair.sv` (Theorem 3), `seq_induct.py`, `seq_model.sh`, `seq_formula.py`
(Q4, Q5), `seq_changes.py`, `tb_seq_all.sv`, `tb_seq_pair.sv` (Q4, Q6), `seq_bind.sv` (Q7).

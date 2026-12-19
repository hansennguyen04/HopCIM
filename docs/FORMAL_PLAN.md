# Proving that the sequencer keeps its timing contract: plan

**Written 2026-12-19, before the first proof run. Not approved or committed yet:** the student asked for the tool and the start of the proof. The SHA-256 of this version is in
`formal/PLAN.sha256`. Later corrections go to `FORMAL_RESULTS.md`, not here. No RTL change, no board.

**Question.** `SWEEP_RESULTS.md` compared the cycle rule with the RTL on 13,225 runs. Is it exact for **every** legal program, with no case left out?

**Why it matters.**
- The sweep sampled the number of positions and 400 random programs. A proof covers all map sizes, all layer sequences and all data.
- The sweep compared totals, so it could not see one idle cycle after a dense vector (its gate W4 failed on that). A proof checks every cycle at the ports, so it should.
- The closest work (Latency Petri Nets, OSDI 2024) names the formal check of a timing interface against RTL as future work.

## 1. What is proved

`formal/contract.sv` is the contract of `SEQ_SPEC.md` §6 written as a small machine. It sees the start, the number of records and the records, never the sequencer. In every cycle it says
whether an input write and a pass start must happen and whether the run is still busy.

**Theorem.** For the unmodified `rtl/cim_gseq.sv` (`DENSE` = `GCONV` = 1) beside the unmodified `rtl/cim_engine.sv`, from reset, for any number of runs and in **every cycle**:

| | Statement |
|---|---|
| A1 | an engine input write happens exactly when the contract says (T1, T2, T3, T5), into the bank it says |
| A2 | a pass starts exactly when the contract says (T4), on the bank it says |
| A3 | `busy_o` and `done_o` are exactly the contract's (T5) |
| S1 | no result is lost (`err_o` stays 0) |
| S2 | no input row is overwritten in the cycle the engine reads it, or between the pass start and that read |

**Assumptions, all about the surroundings and taken from `SEQ_SPEC.md` §2 and §4:**

| | Assumption |
|---|---|
| E1 | reset in the first cycle, not afterwards; one clock |
| E2 | `start_i` and record writes only while idle; 1 to 15 records |
| E3 | every record that is run is legal: type bits w0[3:0] = 0; exactly one of w6[0] (dense) and w6[25] (general) set; R = 1 to 63 |
| E4 | dense: C = 1 to 63 |
| E5 | general: C = 1, 2 or 4; input format 0 to 4; R = taps / (taps per row tile), rounded up; positions × C ≤ 1,024 (the destination bank) |

Everything else is free: weights, inputs, parameters, all other record bits, other memory writes, and the time between runs.

**From the contract to the cycle count.** The contract machine's count equals `gseq_sweep.contract_cycles`, which equals the frozen rule. This step is an argument on paper plus a check on all 10,260 programs of the sweep, not a machine proof.

## 2. Gates

| | Gate | Pass |
|---|---|---|
| F1 | Proof | A1 to A3, S1 and S2 proved for an unlimited number of cycles, by induction, with no assumption beyond E1 to E5. Helper invariants are proved too, never assumed |
| F2 | Second solver | F1 again with a different solver |
| F3 | The contract machine is the contract | its counts equal `contract_cycles` and the frozen prediction on all 13,225 runs of the sweep |
| F4 | The proof can fail | the sweep's variants (a) to (e), and (g), each give a counterexample. (f) changes addresses, not timing, and is left out. **(b) must be caught here** |
| F5 | The assumptions are not empty | all 10,260 sweep programs satisfy E3 to E5, and the prover itself finds a run of two layers that ends |

## 3. Rules

- A counterexample with legal records is reported first, with its cause. Neither RTL nor contract is changed to make the proof pass.
- If an assumption has to be added or narrowed, the results file lists it as a change to this plan, with the counterexample that forced it.
- A bounded result (no error in the first n cycles) is called bounded, never "proved".
- If the induction cannot be completed, the result is "not proved", and the paper keeps the sweep only.

## 4. What may be said

| Result | Allowed |
|---|---|
| F1 to F5 pass | "A machine-checked proof shows that the sequencer's RTL meets its timing contract in every cycle, for every legal program in its dense and general convolution modes and for all data" |
| otherwise | what was proved, and the bound or the gap |

**Always said with it:** the contract, the RTL and the proof have the same author; the proof is about RTL, not about the FPGA or a chip; the older modes (ResNet8's convolution, addition, pooling) and
the keyword-spotting sequencer are not covered; the outputs' values are not proved, only tested (W1); the tools (Yosys, its SystemVerilog reader, the solvers) are trusted.

**Not claimed:** "first". Proving RTL properties by induction is standard practice; what is of interest is that the timing interface was written first and covers whole networks.

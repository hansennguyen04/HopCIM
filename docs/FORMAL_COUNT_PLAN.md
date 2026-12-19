# One formula for every layer's cycles, proved on the hardware: plan

**Approved by the student on 2026-12-19 and fixed by this commit, before the first proof run.** Corrections go to `FORMAL_COUNT_RESULTS.md`. No RTL change, no board.

**Goal.** Replace "we predicted five networks exactly" by a statement about all layers:

> **cycles of a layer = (n − 1) × max(9, w) + w + 37**, and 9 more for the first layer of a run

`n` is the number of passes (positions × column tiles × row tiles) and `w` the number of input words of the layer's first pass. The first term says who sets the pace: the engine (9 cycles per pass) or the
input fetch (`w` words, one per cycle).

## 1. Why this makes the paper stronger

| Today | After this step |
|---|---|
| The RTL keeps the timing contract in every cycle (proved); the step to a layer's total is an argument on paper | **Every link is checked by machine,** from the compiler's number to the RTL's `busy_o` |
| The cycle rule is a program with a loop over all passes | **One line** that a designer can use by hand |
| "Exact on the networks we ran" | **Exact for 1,557,284 layers,** in any sequence of up to 15, for any data |
| "Passes × 9" is a rival that is often nearly right | The formula **explains** it: with 8 words per pass it is exactly 9n + 36. It also says when it fails: above 9 words |

## 2. What is already known

Found on 2026-12-19 while preparing this plan, by comparing numbers that existed before; nothing has been proved yet.

- The formula equals the frozen cycle rule (`ad_sched.gseq_cycles`) for **every** legal layer of the dense and general modes: 0 differences in 342,532 timing classes, which cover 1,541,408 convolution layers and
  15,876 dense layers. It equals the contract on all 10,260 programs of the sweep.
- It gives the RTL's count of all 19 layers of anomaly detection, DNN-S and CNN-S, and of the nine convolutions of ResNet8, which use an older mode: 28 of the 29 compute layers on this sequencer. The
  29th, ResNet8's last layer, takes 3 cycles less.

So the outcome of C4 is known, and C1 is expected to pass. The proof is what is new.

## 3. What will be proved

**Theorem.** Take any program of 1 to 15 legal records (E1 to E5 of `FORMAL_PLAN.md`), any data, and any number of runs. If a run starts in cycle `s`, `busy_o` falls in cycle `s + 9 + Σ [(n − 1) × max(9, w) + w + 37]`,
with the sum over its records and `n` and `w` computed from the record's fields alone. `done_o` rises in that cycle and in no other.

**The chain:** compiler's number = formula (C4) = contract machine's total (C1) = RTL's total (already proved in every cycle; checked again in one model by C3).

**How.** A small checker beside the contract machine adds up the formula as records are read and counts cycles. The proof is by induction, as before. Helper invariants are proved too, never assumed. If the solver
cannot handle the product `n × max(9, w)`, the proof is split into one case per value of `w` (1 to 64), which loses nothing.

## 4. Gates

| | Gate | Pass |
|---|---|---|
| C1 | Theorem | proved on the contract machine for an unlimited number of cycles and runs, with no assumption beyond E1 to E5 |
| C2 | Second solver | C1 again with a different solver |
| C3 | One model | the same statement proved with the unmodified `cim_gseq.sv` and `cim_engine.sv` in the same model, for 128 and 512 tiles |
| C4 | The compiler's number is the formula | equal for every legal layer (all classes, none sampled) and for the sweep's 10,260 programs; the checker's `n` and `w` equal the compiler's for every legal record |
| C5 | The proof can fail | a counterexample for each of these six: formula with + 36 for + 37, with max(8, w), with the last pass's `w`; contract with a 10-cycle engine, with the next layer at p + 38, with busy low at p + 33 |
| C6 | Not empty | the prover itself finds a finished run with one layer paced by the engine and one paced by the fetch (`w` above 9) |

Each change in C5 alters the total of at least one legal program, so each can be caught. The change to the last pass's `w`, for example, alters 128,000 of the 326,656 convolution classes.

## 5. Rules

- A counterexample with legal records is reported first, with its cause. RTL, contract and formula stay as they are.
- A bounded result is called bounded, never "proved". If C1 or C3 is not completed, the results file says which link of the chain is still on paper.
- New files only: `formal/count.sv`, `formal/count_top.sv`, `formal/prove_count.sh`. `formal/contract.sv` is frozen for the labmate test and is not touched.
- **The labmate does not get this formula** before handing over their module.

## 6. What may be said if C1 to C6 pass

> One formula gives the cycles of every layer that the dense and general modes accept. A machine-checked proof shows that the RTL takes exactly that many, in any sequence of layers and for any data.

With it, in one sentence: it is a proof about the RTL, written by the same authors, and it does not cover the keyword-spotting sequencer or ResNet8's older modes.

## 7. What could follow, each with its own plan

1. **ResNet8's modes.** Nine of its ten compute layers already follow the formula. Adding them would put four of the five networks under the proof.
2. **The keyword-spotting sequencer.** That would be all five.

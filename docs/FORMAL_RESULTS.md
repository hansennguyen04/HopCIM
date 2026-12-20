# The sequencer keeps its timing contract: proof results

Plan: [`FORMAL_PLAN.md`](FORMAL_PLAN.md), written before the first proof run, SHA-256 in `formal/PLAN.sha256`, unchanged. It was not approved or committed beforehand. Log: `sim/logs/formal_proof.log`.

**Status, 2026-12-19: F1 to F5 pass.** In every cycle of every legal program, the RTL writes its inputs, starts its passes and ends its run exactly when the contract says.

## 1. Gates

| | Gate | Result |
|---|---|---|
| F1 | Proof | **PASS.** A1 to A3, S1 and S2 by induction, for an unlimited number of cycles and runs (bitwuzla, 30 s). 1,026 assertions in the solver's model, all proved, none assumed |
| F2 | Second solver | **PASS.** z3 proves all 1,026, each on its own, with a separate driver (`formal/induct.py`) |
| F3 | The contract machine is the contract | **PASS.** All 13,225 counts of the sweep equal the frozen prediction |
| F4 | The proof can fail | **PASS.** All six broken variants give a counterexample (below) |
| F5 | The assumptions are not empty | **PASS.** All 10,260 sweep programs are legal under E3 to E5; the prover finds a run of two layers that ends 85 cycles after its start, as the contract gives by hand (14 + 1 + 37 + 1 + 32) |

F1 and F2 were run for 512 tiles (as in the sweep) and 128 tiles (as on the board). RTL as in the sweep: `f01dc9869e7459ec…` (sequencer), `a03ca16a2e1c76cc…` (engine).
Tools: OSS CAD Suite 2026-12-18 (Yosys 0.72+30), Verilator 5.040.

| | Broken variant | Sweep (totals) | Proof |
|---|---|---|---|
| a | one idle cycle after every vector, general mode | caught | refuted |
| b | one idle cycle after every vector, dense mode | **not caught** | **refuted:** the second input write comes one cycle late |
| c | a bank is refilled only 12 cycles after its pass started | caught | refuted |
| d | a pass starts one cycle late | caught | refuted |
| e | a layer ends one cycle late | caught | refuted |
| g | two idle cycles after every vector, dense mode | caught | refuted |

## 2. What it adds to the sweep

- **Nothing is sampled in the shapes.** It covers 957 convolution shapes at every legal map size (1,541,408 layers) and 15,876 dense shapes, in any sequence of up to 15 layers, for any data.
- **It looks at every cycle, not at totals.** The sweep's failed gate W4 was about an idle cycle that totals cannot show. The proof shows that there is none: T2 holds in every cycle.
- **Two safety properties for all programs:** no result is lost, and no input row is overwritten before the engine has read it.

## 3. From the contract to the cycle count (on paper, not machine-checked)

**Since 2026-12-20 this step is machine-checked too, with one formula for every layer:** [`FORMAL_COUNT_RESULTS.md`](FORMAL_COUNT_RESULTS.md).

Let `g(k)`, `P(k)` be the last gather cycle and the pass start of vector `k` in the frozen rule (`ad_sched.gseq_cycles`), and `e(k)`, `p(k)` the last write and the pass start in the contract, for a layer whose first
write is in cycle `d`. The rule's first gather is in cycle 0.

1. Claim: `e(k) = g(k) + d` and `p(k) = P(k) + d − 2`. It holds for `k = 0`. If it holds before `k`, the contract's first write max(`e(k−1)` + 1, `p(k−2)` + 3) is `d` plus the rule's max(`g(k−1)` + 1, `P(k−2)` + 1),
   and the contract's pass start max(`e(k)` + 1, `p(k−1)` + 9) is `d − 2` plus the rule's max(`g(k)` + 3, `P(k−1)` + 9).
2. The rule's requantiser needs 8 cycles per chain and chains end at least 9 cycles apart, so it never waits: the rule's layer ends at `P(last)` + 14 + 8 + 8 + 4 = `P(last)` + 34.
3. First layer, `d` = 14: the run ends at `p(last)` + 32 = `P(last)` + 44, which is the rule's 34 + 1 + 9. Any later layer starts writing 5 cycles after the end a run of the layers before it would have
   (37 − 32), so it adds `P(last)` + 5 − 2 + 32 = `P(last)` + 35, which is the rule's 34 + 1.

So the frozen rule gives the contract's count for every legal program. F3 and the 10,260 programs of `model/sweep_prediction.json` agree.

## 4. What may be said

> A machine-checked proof shows that the sequencer's RTL meets its timing contract in every cycle, for every legal program in its dense and general convolution modes and for all data.

**Always said with it:** the contract, the RTL and the proof have the same author; the proof is about RTL, not about the FPGA or a chip; the older modes (ResNet8's convolution, addition, pooling) and the
keyword-spotting sequencer are not covered; the outputs' values are tested (W1), not proved; the tools are trusted.

**Not claimed:** "first". Induction on RTL properties is standard practice.

## 5. Disclosures

- The author expected a pass: the sweep had found no difference.
- The helper invariants were written by hand with AI help, from reading the RTL. They do not need to be trusted, because all of them are proved. In simulation (`formal/tb_invariants.sv`) they also held in every cycle of all 10,260 sweep programs.
- Two invariants were missing at first; each time the solver showed an unreachable state. One invariant was rewritten with shifts instead of a product so that z3 could prove it. Neither RTL, contract nor theorem was changed.
- A third solver, yices, proved 1,025 of the 1,026 and did not finish the last one in 250 s (the count of remaining chains). It found nothing false.
- The search for a counterexample to variant (e) and the search of F5 were restricted to one-word layers to save time. The proof itself has no such restriction.
- Earlier proofs of timing were searched for after this proof was done (2026-12-19). Proving timing on RTL is not new: latency bounds taken from a specification were proved on Verilog in 2012 (Holcomb et al., 10.1109/TCAD.2014.2331342), and an IBM patent (US 10699049) puts proved latencies into a performance model. No proof was found that an accelerator takes exactly the cycles of its timing model for a whole class of layers; OSDI 2024 (its section 6) plans tools to "formally validate LPNs against the RTL". IEEE Xplore has not been searched.
- In F1 a record write in the start cycle is allowed, as the plan says; an earlier draft of the harness forbade it.

## 6. Reproduce

```
formal/prove.sh <out> <worlds of the sweep> <broken variants of the sweep>      # 9 minutes; OSS_CAD=<folder of the OSS CAD Suite>
```

Files: `formal/contract.sv` (the contract as a machine), `formal/gseq_formal.sv` (assumptions, theorem, invariants), `formal/flow.sh`, `formal/induct.py`, `formal/check_contract.sh`, `formal/tb_*.sv`.

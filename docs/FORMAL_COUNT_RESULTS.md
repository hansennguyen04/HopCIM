# One formula for every layer's cycles, proved on the hardware: results

Plan: [`FORMAL_COUNT_PLAN.md`](FORMAL_COUNT_PLAN.md), fixed by commit `95e2d45` before the first proof run, unchanged since. Log: `sim/logs/formal_count.log`.

**Status, 2026-12-20: C1 to C6 pass.** For every legal layer of the dense and general convolution modes, the RTL takes exactly

> **cycles = (n − 1) × max(9, w) + w + 37**, and 9 more for the first layer of a run

`n`: passes (positions × column tiles × row tiles); `w`: input words of the layer's first pass. This is proved for 1,557,284 layers, in any sequence of up to 15, for any data and any number of runs.

## 1. Gates

| | Gate | Result |
|---|---|---|
| C1 | Theorem | **PASS.** Proved by induction on the contract machine, for an unlimited number of cycles and runs, with E1 to E5 as the only assumptions. 471 statements, all proved (bitwuzla) |
| C2 | Second solver | **PASS.** yices proves all 471 as well |
| C3 | One model | **PASS.** The same theorem with the unmodified `cim_gseq.sv` and `cim_engine.sv` in the model, on the RTL's own `busy_o` and `done_o`: 1,499 statements, all proved, for 128 tiles (as on the board) and for 512 |
| C4 | The compiler's number is the formula | **PASS.** 0 differences on all 1,557,284 legal layers (1,541,408 convolution, 15,876 dense) and on the sweep's 10,260 programs. The checker's `n` and `w` equal the compiler's on every one |
| C5 | The proof can fail | **PASS.** Each of the six changes gives a counterexample (below). The induction script also rejects a wrong formula (+ 36): 56 of the 471 statements fail |
| C6 | Not empty | **PASS.** The prover finds a finished run of two layers, the first paced by the engine, the second by the fetch. It ends 113 cycles after its start, as the formula gives by hand (9 + 47 + 57) |

| Change (C5) | The prover's counterexample ends in step |
|---|---:|
| formula with + 36 for + 37 | 48 |
| formula with max(8, w) | 57 |
| formula with the last pass's `w` | 64 |
| contract with a 10-cycle engine | 58 |
| contract with the next layer at p + 38 | 87 |
| contract with busy low at p + 33 | 49 |

RTL as in the sweep and the first proof: `f01dc9869e7459ec…` (sequencer), `a03ca16a2e1c76cc…` (engine). Tools: OSS CAD Suite 2026-12-18 (Yosys 0.72+30), Verilator 5.040.

## 2. What it adds

- **The chain has no step on paper any more.** The compiler's number is the formula (C4), the formula is the contract's total (C1), and the RTL's `busy_o` falls in exactly that cycle (C3). This closes section 3 of
  `FORMAL_RESULTS.md`.
- **The whole timing of a layer is one line** that a designer can use by hand. The first term says who sets the pace: the engine (9 cycles per pass), or the input fetch (`w` words, one per cycle).
- **It explains the simple rule "passes × 9".** With 8 words per pass the formula is 9n + 36, so the simple rule is nearly right for long layers. Above 9 words the fetch sets the pace and the simple rule fails.
- **Every run ends.** The clock is bounded for every legal program, so no legal program can hang the sequencer.
- **It covers real networks.** All 19 layers of anomaly detection, DNN-S and CNN-S use these two modes, and their measured RTL counts equal the formula.

## 3. What may be said

> One formula gives the cycles of every layer that the dense and general modes accept. A machine-checked proof shows that the RTL takes exactly that many, in any sequence of layers and for any data.

With it, in one sentence: it is a proof about the RTL, written by the same authors, and it does not cover the keyword-spotting sequencer or ResNet8's older modes.

**Since 2026-12-20 ResNet8's modes are covered too:** [`FORMAL_NET2_RESULTS.md`](FORMAL_NET2_RESULTS.md).

## 4. Disclosures

- The outcome was expected: section 2 of the plan lists the comparisons made before it.
- **The proof is split into small statements.** A first version had 414. bitwuzla proved it, but yices needed 11 minutes for one product. That product was then stated once per pace (`w` = 10 to 64) and three
  bounds were added. Neither RTL, contract, formula nor theorem was changed.
- **Each statement is proved from a short list of earlier ones** (`formal/count_lists.json`), found with bitwuzla. A list is only a hint: with too few facts a proof fails, and it can never make a false statement pass. Some lists use facts
  about the same cycle; the script checks that these uses form no circle.
- z3 was tried first as the second solver. It was stopped before finishing, so the second solver is yices. No solver found anything false in the final statements.
- The helper statements were written by hand with AI help. They do not need to be trusted, because all of them are proved.
- Four files beyond the plan's list were added: `formal/tb_formula.sv`, `formal/count_formula.py` (both for C4), `formal/induct_core.py` and `formal/count_lists.json`.
- C6's search was restricted to one run of stored records. The proof has no such restriction.

## 5. Reproduce

```
formal/prove_count.sh <out> ["C1 C4"]      # all six gates: about 50 minutes, 4 processes; OSS_CAD=<folder of the OSS CAD Suite>
```

Files: `formal/count.sv` (formula, checker, theorem, helper statements), `formal/count_top.sv` (the two models), `formal/induct_core.py`, `formal/count_lists.json`, `formal/count_formula.py`, `formal/tb_formula.sv`.

# Prior art for claim 2 (cycles predicted before the RTL), 2026-12-18

A targeted check, not a systematic search. 13 queries on OpenAlex (`https://api.openalex.org/works`, no key, `per_page=5`):
8 known-item title lookups and 5 topic searches. Raw results with abstracts: `openalex_lookups.json` (10 queries) and
`openalex_lookups_2.json` (3 queries). Evidence below is from **abstracts only**; nothing here was read in full.

## What exists

| Work | What the abstract states | Effect on HopCIM's claim 2 |
|---|---|---|
| **Aladdin**, ISCA 2014 (10.1109/isca.2014.6853196) | A **pre-RTL** power-performance accelerator model; performance **within 0.9 %** of RTL implementations (power 4.9 %, area 6.6 %) | "Predicting an accelerator's cycles before RTL" is not new. HopCIM differs in being exact (0 cycles) and pre-registered, not in predicting before RTL |
| **DERCA**, RTSS 2025 (10.1109/rtss66672.2025.00039) | A DNN accelerator with **cycle-level determinism**, EDF scheduler, WCET and schedulability analysis, on AMD VCK190, open source | "A deterministic, timing-predictable DNN accelerator" is not new |
| Time-predictable DNN on FPGA SoC, RTSS 2021 (10.1109/rtss52674.2021.00047) | Execution model and response-time analysis for Xilinx's DPU, from profiling | Timing analysis of DNN accelerators is established in real-time systems |
| Dahlia, PLDI 2020 (10.1145/3385412.3385974) | A type system that restricts HLS to programs that compile predictably | Predictability as a design-language property |
| PRET machine, DAC 2007 (10.1145/1278480.1278545) | Precision-timed processors: repeatable timing as a first-class design goal | The lineage of "design the hardware so timing is predictable" |
| gem5 digital IMC model, SOCC 2026 (10.1109/socc71045.2026.11773907) | **Cycle-accurate model of digital IMC accelerators** in an edge SoC; cycle-time errors up to 1.0 % against reported silicon (**read in full since: this is clock time per operation, not the cycles of a layer; see the third check**) | Closest in domain: digital IMC, edge SoC, cycle model. Validated after the fact, against published chips, approximately |
| Cycle-accurate timing models generated from RTL, ICCAD 2024 (10.1145/3676536.3676657) | Timing models derived **from** existing RTL by dependency analysis | The opposite direction: HopCIM's contract comes first and the RTL follows |
| NeuroSim validation, Front. AI 2021 (10.3389/frai.2021.659060) | CIM simulator calibrated to a 40-nm RRAM macro, chip-level error under 1 % **after calibration** | Calibrated, not predicted |
| Timeloop (ISPASS 2019), MAESTRO (MICRO 2019), SCALE-Sim (arXiv 2018), ZigZag (TC 2021), ZigZag-IMC (arXiv 2023), CiMLoop (ISPASS 2024) | Analytical or cycle-accurate DNN/CIM accelerator models for design-space exploration. The abstracts give no validation errors except where noted | Validation numbers must come from the full texts; do not quote any from memory |

## What this leaves for HopCIM

Not new: predicting accelerator performance before RTL; deterministic DNN accelerators; cycle-accurate digital-IMC models.

Possibly new (to be checked in IEEE Xplore and in the full texts of Aladdin, DERCA and the gem5 IMC model), as a combination:
1. **exact**, zero cycles in every layer, where prior work reports about 1 %;
2. **committed before the RTL and tested blind**, on published model files the flow had never seen, including a new hardware mode;
3. derived by the **compiler from the model file**, for digital CIM, together with **output exactness** to a named outside reference;
4. on a complete RISC-V device, on the board.

Wording to avoid: "first predictable / deterministic DNN accelerator", "first pre-RTL performance model", "first cycle-accurate CIM model".

# Second check, 2026-12-19

Why: the first check did not look at statically scheduled processors. 29 more queries on OpenAlex (8 known titles, 21 topics; raw results with abstracts in `openalex_3.json` and
`openalex_4.json`; U2 returned nothing) and 5 on arXiv (nothing relevant beyond the table). IEEE Xplore still not searched. Abstracts only, except TPCS (arXiv full text, searched for its
claims and method, not read line by line).

| Work | What it states | Effect on claim 2 |
|---|---|---|
| **Groq TSP**, ISCA 2020 (10.1109/isca45697.2020.00023) and ISCA 2022 (10.1145/3470496.3527405) | "guaranteeing determinism by eliminating all reactive elements in the hardware", for "precise reasoning and control of hardware components" | **A serious neighbour.** Exact cycle counts of neural networks from the program are known practice on finished silicon |
| **TauLang**, arXiv 2611.06079 (2026) | On statically scheduled accelerators "the compiler must fix the exact slice and issue cycle of every operation" | Confirms the point above |
| **TPCS**, IEEE TC 2026 (10.1109/tc.2026.3765491, arXiv 2610.13067) | Cycle-accurate model written before the RTL; "cycle-level waveform agreement on the evaluated traces"; generates the RTL from the model | **Exact before RTL exists already,** for a full executable model of the design from which the RTL is generated |
| LightningSim, FCCM 2023 (10.1109/fccm57271.2023.00010) | 99.9 % accurate cycle counts of high-level-synthesis designs, without RTL simulation | Near-exact prediction from source; the tool also makes the hardware |
| Filament, PLDI 2023 (10.1145/3591234); Anvil, 2026 (10.1145/3779212.3790125, title only) | Timing as part of a module's interface, checked by the language | The idea of a timing contract at module ports is not new |
| The Case for Performance Interfaces for Hardware Accelerators, HotOS 2023 (10.1145/3593856.3595904) | Accelerators should come with "performance interfaces" | **The closest idea to a small timing contract.** Its follow-up is OSDI 2024, read in the third check |
| 3LA, TODAES 2024 (10.1145/3639051) | End-to-end tests of prototype accelerators on unmodified applications through a formal interface | Neighbour of claim 1 (outputs) |

**What this leaves.** Not new: exact counts on a deterministic machine; exact models before RTL; timing contracts. Still not found, as a combination: a contract of **six numbers** (one write
per cycle, five latencies) that fixes every cycle of every layer a digital CIM sequencer accepts, fixed before RTL that is not generated from the model, applied to published model files, with outputs equal to a
named reference. The "every layer" part was shown on 2026-12-19 (`docs/SWEEP_RESULTS.md`); not yet that a second person's hardware meets it (`docs/INDEP_GATES.md`).

**Done in the third check, except Groq ISCA 2022.** To read in full (student, institutional access): Aladdin; DERCA; the gem5 digital-CIM model (the university's copy refuses automated download); the HotOS 2023 paper and its follow-ups; Groq ISCA 2020.

# Third check, 2026-12-19: seven papers read in full

**Question.** Which parts of "every layer's cycles, fixed before the RTL, with zero error" does each paper already show? **Unit:** one predicted cycle count compared with one measured count.

**Read:** DERCA, Aladdin, the gem5 digital-CIM model and Groq ISCA 2020 (PDFs from the student); HotOS 2023 and OSDI 2024 (open access); TPCS (arXiv v1). One reader, no second
screening. Not a systematic review.

## What each paper shows

| Paper | What is predicted | When, relative to the hardware | Error, and against what | Where in the paper |
|---|---|---|---|---|
| **Aladdin** (ISCA 2014) | Cycles of a fixed-function accelerator from C code and user-set parameters | The tool needs no RTL. The authors built RTL for the comparison; whether the numbers were fixed first is not stated | **0.9 % on average,** 0.2 to 2.6 % per benchmark: 8 kernels at 6 design points each, and 3 hand-written designs. Memory answers in one cycle | §4.3, Fig. 8 |
| **DERCA** (RTSS 2025) | Upper bounds for six operations (load, compute, store, recompute, two preemption costs), and exact scheduler steps | After: "directly derived from the design" | **Bounds 0.012 to 0.76 % above the longest measured time.** Load and store vary from run to run (DRAM). No predicted cycle count of a layer or network is compared with a measured one | §III-B, Table II, §V-B |
| **gem5 digital CIM** (SOCC 2026) | Time of one matrix-vector operation of 7 published macros; layer times in simulation | After: clock, bits per cycle and energy per operation are inputs taken from the same chips (Table I) | **At most 1.0 % in clock time.** All seven values follow from input bits / (bits per cycle × clock) in their own Table I (recomputed; within rounding), so this checks the clock, not a layer. Its ResNet layer times are compared with no hardware | Tables I, IV, VI |
| **Groq TSP** (ISCA 2020) | "the exact latency of each layer" of ResNet50; ResNet101 and 152 "to the cycle" from ResNet50 | After: silicon was back | **Exactness is stated, no table of predicted against measured cycles.** The projected networks were not run | §IV-F, Eq. 4 |
| **Performance interfaces** (HotOS 2023) | Latency and throughput from a short text, a Python function or a Petri net | After: written from existing RTL | Python: 2.1 % average, 10.3 % worst (JPEG). Petri net: 0.09 % (JPEG), 1.5 % and 9.3 % worst (VTA, a deep-learning accelerator) | §3, Table 1 |
| **Latency Petri Nets** (OSDI 2024) | Cycles of 5 open accelerators; tools derive a readable formula, a fast simulator and proofs | After: "manually inspecting the RTL source code". **§6 says one could be written before the RTL is finished; not tried** | **1.7 % average, below 10 % worst;** derived formulas 0.05 to 19.5 % average | §5.2, Fig. 3, Table 3, §6 |
| **TPCS** (TC 2026) | Every register's value in every cycle | Before: the model is the design, and the RTL is **generated from it** | **0** on five traced runs of a RISC-V core, AES and a systolic array | Tables III, IV |

Found on the way, abstract or part only: **Assassyn** (ISCA 2025, 10.1145/3695053.3731004), one source for simulator and RTL, error 0 as TPCS reports it; **Mei et al.** (DATE 2022,
10.23919/DATE54114.2022.9774728), an analytical latency model of a 7-nm deep-learning accelerator, **94.3 % average accuracy on 10 layers** against RTL simulation: the fair picture of a usual
early estimate; **PaceRV** (arXiv 2611.02974), a sizing rule declared in advance that predicts exactly on held-out programs: fixing predictions first is not unique to us either.

Papers citing the two EPFL papers (OpenAlex 4, Semantic Scholar 8 and 4, `openalex_5.json`, `s2_*_citing.json`): none writes the interface before the RTL. Two web searches also found none.

## What this changes

1. **The exactness itself is not the news.** Groq states it, TPCS and Assassyn have it by generating the hardware from the model. In both cases model and hardware share one source, or the model is
   read off the finished hardware.
2. **The closest idea is the EPFL performance interface,** not Aladdin. Our five latencies and one write per cycle are a performance interface. Theirs are distilled from RTL; ours was
   written first and the RTL had to meet it. Their §6 names this use and does not test it. This is the clearest gap the seven papers leave.
3. **Which of our results carry the novelty.** CNN-S does: the hardware mode did not exist. DNN-S, and the shape sweep, predict new programs on finished hardware, which Groq
   already claims. They show that the result is sound, not that it is new.
4. **The independent build matters more than we thought.** In all seven papers, the model and the hardware come from the same source or the model comes from the hardware. A second person
   building to the written interface is the one test none of them has.
5. **Say when exactness holds.** Everything is on chip, nothing arbitrates, timing does not depend on data. DERCA's load times vary because of DRAM; Groq removes arbiters and caches for the same
   reason. Outside these conditions we claim nothing.
6. **Do not cite the gem5 paper as "within 1 % in cycles".** Use Mei et al. (94.3 %) and Aladdin (0.9 %) for the usual error.

## Claim that survives (replaced by the fourth check below)

> A performance interface for a digital compute-in-memory sequencer, one input write per cycle and five latencies, was written before the hardware. From it and a published model file, a compiler
> computed the cycles of every layer, and the RTL, which is not generated from the model, and the FPGA then took exactly those cycles.

**Not shown by any of the seven:** the interface fixed first, RTL not generated from the model, zero error in every layer, published networks on a board, all together. **Still open:** IEEE Xplore has not been
searched; Groq ISCA 2022, AutoDNNchip (10.1145/3373087.3375306) and Lübeck et al. (10.1145/3715122) are not read in full. Keep "to our knowledge" and no "first" until the Xplore search is done.

## IEEE Xplore search for the student (about 1 hour)

Advanced Search → Command Search, years 2015 to 2027. Paste each line; export the first 50 results of each as CSV into this folder (`xplore_1.csv` …). Claude then screens them against the claim above.

1. `("Document Title":accelerator OR "Document Title":"neural network") AND ("Abstract":"cycle-accurate" OR "Abstract":"cycle accurate") AND ("Abstract":"before RTL" OR "Abstract":"pre-RTL" OR "Abstract":"prior to RTL")`
2. `("Abstract":"compute-in-memory" OR "Abstract":"computing-in-memory" OR "Abstract":"in-memory computing") AND ("Abstract":"cycle-accurate" OR "Abstract":"latency model" OR "Abstract":"performance model") AND ("Abstract":FPGA OR "Abstract":RTL OR "Abstract":silicon)`
3. `("Abstract":"deterministic latency" OR "Abstract":"deterministic execution" OR "Abstract":"predictable latency") AND ("Abstract":"neural network" OR "Abstract":"deep learning") AND "Abstract":accelerator`
4. `("Abstract":"performance interface" OR "Abstract":"timing contract" OR "Abstract":"latency contract" OR "Abstract":"latency specification") AND "Abstract":hardware`
5. `("Abstract":"exact cycle" OR "Abstract":"exact latency" OR "Abstract":"cycle-exact") AND ("Abstract":accelerator OR "Abstract":"neural network")`
6. `("Abstract":"analytical model" OR "Abstract":"performance model") AND ("Abstract":"zero error" OR "Abstract":"no error" OR "Abstract":"100% accuracy") AND "Abstract":accelerator`

A paper ends the claim only if it has all four: the timing fixed before the RTL, RTL not generated from the model, every layer exact, real networks. One or two of them belong in related work.

# Fourth check, 2026-12-19: earlier proofs of hardware timing

**Question.** Has anyone proved, on the RTL, that an accelerator takes exactly the cycles its timing model gives? **Screening:** one reader, by title, then abstract or full text. Not a
systematic review.

**Searched** (`formal_raw/`): OpenAlex, 19 queries (O1 to O19); arXiv, 6 (A1 to A6); Semantic Scholar, 6, of which **5 failed** (the service refused or timed out; O11 to O19 replace them in
part). 384 records, 361 different titles. Two queries were cut at the first 40 to 50 of 73 to 88 hits and one at 40 of 685. Eleven web searches, and the papers citing UltraTrail, HANNAH and Lübeck et
al. (OpenAlex: 56, 22 and 3, titles only). IEEE Xplore has not been searched.

## Proofs of timing on hardware

| Work | What is proved | Difference from ours | Read |
|---|---|---|---|
| **Holcomb et al.** (MEMOCODE 2012; TCAD 2014, 10.1109/TCAD.2014.2331342) | An upper bound on packet latency in an on-chip network, by k-induction. The bound comes "from the high-level specification" and is proved "on the bit-level (Verilog) implementation" | A bound (within a few cycles of the tightest), not an exact count; a network, written in Verilog for the study | 2012 paper, in part |
| **Kailas, IBM** (US 10699049, priority 2015) | Minimum or maximum latency or throughput of an RTL block; the "provably accurate" number then goes into a performance model | The number is found from finished RTL, the opposite order; no experiment | claims, part of the text |
| **Darbari, Singleton, Imagination** (US 10963611, priority 2016) | Cycles between start and end of a task: meets a limit, best case, worst case, for all inputs | Best and worst case of a block, not a rule for every layer | claims, part of the text |
| **RTL2MµPATH** (MICRO 2024, arXiv 2409.19478) | Which state each processor instruction visits in which cycle, found by model checking on a RISC-V core | Derived from finished RTL, for security; no program-level count | in part |
| **SIC** (RTSS 2018, 10.1109/RTSS.2018.00060) | A processor core has no timing anomalies | On a model of the pipeline; a property of timing, not a count | abstract |
| **Filament** (PLDI 2023) | A type checker guarantees that modules meet the cycles in their interfaces | Design must be written in Filament; signatures of outside Verilog modules are trusted | in part |
| **Wu et al.** (ICFEM 2023, 10.1007/978-981-99-7584-6_10, NVDLA and VTA), 3LA, A-QED | Accelerator outputs or ordering | No cycle counts | abstract, word search |

**Not found:** a proof that an accelerator's RTL takes exactly the cycles of its timing model, for a whole class of layers. OSDI 2024 names it as future work.

## Found on the way: exact cycle models of a keyword-spotting accelerator

This matters more for the lead claim than the proofs do.

- **HANNAH** (Gerum et al., DSD 2022, 10.1109/DSD57027.2022.00056; arXiv 2209.03807). A formula per layer for UltraTrail, a keyword-spotting accelerator of the same group. Against RTL simulation:
  "The analytical performance model has **no deviation** as the behavior of the hardware accelerator is modelled exactly" (§V-B; Fig. 6 shows 0.00 for six networks, three speech tasks).
  The search chose the array size with this model before that configuration was simulated. Read: §III-C, §V-B, Fig. 5 and 6.
- **Lübeck et al.** (TECS 2025, 10.1145/3715122; arXiv 2409.08595). TC-ResNet8 on UltraTrail: 22,484 predicted, 22,481 in RTL simulation; the three cycles are instruction fetch. On Gemmini, 0.6 to
  2 % per network and 3.7 to 9.8 % per layer.
- **Chovatiya et al., Infineon** (DVCon Europe 2025, paper 129). A model of a small neural processor against RTL on MLPerf Tiny: below 10 % error on 84 % of the layers. A fair picture of usual practice.

- **UltraTrail itself** (Bernardo et al., TCAD 2020, 10.1109/TCAD.2020.3012320; PDF from the student, §IV, §V and Tables I to III read). §IV-E gives the formula for one layer, for stated ranges of six layer
  parameters. Table III lists the cycles of all 13 layers of TC-ResNet8, 22,481 in total. We recomputed all 13 rows from the formula: equal. The 2025 paper measures the same 22,481 in RTL simulation, so
  this is a published per-layer prediction that the RTL matches in total.
  - **Order: not stated.** The purpose is to know the time "before the neural network is deployed onto the target hardware", so before the network runs, not before the hardware is built.
  - **No check in that paper:** Table III comes from the formula; no simulated or measured count is given beside it. The check is in HANNAH and in the 2025 paper, by overlapping authors.
  - **No proof** that the formula holds over the stated ranges.
  - **Why it is simple:** the design has no stalls (§IV-A), so a layer takes one cycle plus one per loop step.

**Would such a formula be enough for our hardware?** (exploratory, from `model/flow_results/ablation_timing.json`) Passes × 9 plus one constant, 36, gives 20 of the 29 convolution and dense layers on `cim_gseq` exactly. The
other nine are off by up to 10 cycles, except CNN-S's first layer: 5,076 against 22,446, because there the input fetch sets the pace. So the full rule is needed for exactness in every layer, and
clearly needed when the fetch is slower than the engine. For most layers of our networks the simple form is already close: say so.

## What this changes

1. **Zero cycle error on a small keyword-spotting accelerator is not new.** It was published in 2022. The sentence "zero error in every layer" cannot carry the paper.
2. **The proof technique is not new either.** Proving a bound from the specification on Verilog dates from 2012. Say "standard induction".
3. **What none of them shows:** that the timing was fixed before the hardware (UltraTrail does not say), and the exactness proved for every legal layer and any data, instead of shown on a few networks. HANNAH's evidence is six networks. Ours is the proof, the sweep, and one
   hardware mode (CNN-S) that was written after its timing rule.
4. **So the proof moves to the front,** and the predictions on five networks support it.
5. **The weakest step is now the paper argument** from the contract to a layer's total. It should be machine-checked too.

## Claim that survives (replaces the one above)

> The timing of a digital compute-in-memory sequencer, one input write per cycle and five latencies, was fixed before the hardware mode that uses it. The RTL is proved to keep it in every cycle, for
> every legal layer of two modes and any data. A compiler's cycle counts are therefore exact for all these layers, not only for the networks that were run.

Keep "to our knowledge", and cite HANNAH, Holcomb et al. and the IBM patent next to it.

## Two more IEEE Xplore queries for the student

7. `("Abstract":"formal verification" OR "Abstract":"model checking" OR "Abstract":"formally") AND ("Abstract":latency OR "Abstract":"cycle count" OR "Abstract":"performance model") AND ("Abstract":accelerator OR "Abstract":"neural network")`
8. `("Abstract":"keyword spotting" OR "Abstract":TinyML OR "Abstract":"ultra-low power") AND ("Abstract":"analytical model" OR "Abstract":"performance model" OR "Abstract":"latency model") AND "Abstract":accelerator`

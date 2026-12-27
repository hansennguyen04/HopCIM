# Paper outline: 6 pages + 1 page of references (ICCAD 2027 format)

Working title: as in `PITCH.md` (two candidates). Labels: [M] measured (RTL, FPGA board), [E] energy-model estimate,
[P] prediction for an unbuilt configuration.

**Updated 2026-12-20:** the one-line cycle formula is proved from the compiler's number to the RTL (`docs/FORMAL_COUNT_RESULTS.md`, C1 to C6 pass). It can open §4 as an equation.
**Later the same day:** the proof covers every mode of `cim_gseq`, so ResNet8 too (155,814 cycles exact; `docs/FORMAL_NET2_RESULTS.md`, R1 to R7 pass). Four of five networks are under it; the DS-CNN's own sequencer was still open (see the next line).

**2026-12-21: all five networks and both sequencers are under the proof** (`docs/FORMAL_SEQ_RESULTS.md`, Q1 to Q7 pass). For the DS-CNN: every input, every setting, longest decision 72,505 cycles.

**Updated again 2026-12-19, after the search for earlier proofs:** zero cycle error on a keyword-spotting accelerator was already published (HANNAH, DSD 2022). **The proof now leads §4;** the five
networks support it. §1's first contribution and the title must follow once the advisor agrees.

**Updated 2026-12-19:** cycle prediction leads, with CNN-S first; ablation section added (§6.1, T3); EPIC and the prior work on prediction added to §7.

## Page budget

| § | Section | Pages | Figures / tables |
|---|---|---:|---|
| 1 | Introduction | 0.75 | F1 |
| 2 | Background and motivation | 0.5 | F2 |
| 3 | The flow: from a model file to an exact program | 1.1 | T1, F3 |
| 4 | Cycles predicted before the hardware | 1.2 | F4, F5 |
| 5 | Implementation: the HopCIM microcontroller | 0.5 | (in F1) |
| 6 | Evaluation: ablations, system, energy, threats | 1.5 | T2, T3, F6 |
| 7 | Related work and conclusion | 0.45 | T4 |
| | References | 1.0 | |

## Section by section

### 1. Introduction (0.75 page)
- **Opening:** a designer who maps a published network to a CIM accelerator learns two things late: each layer's cycles, and whether the
  hardware still gives the published model's answers. Cost models are usually approximate; deployments often retrain, binarise or alter the
  model (HTVM changes the DS-CNN's first filter on DIANA).
- **Question:** can both be fixed from the model file, before the hardware is built?
- **Contributions**, one sentence each with the headline number:
  1. **Prediction:** a flow that writes the program and predicts every layer's cycles from the model file, committed before the RTL. CNN-S, on a hardware mode
     that did not exist yet: 46,002 against 46,002, every layer, where passes × 9 is 38 % off.
  2. **Exactness and what it protects:** ten published models equal TensorFlow Lite; dropping its rounding changes 2.4 to 17 % of decisions on the
     eight tested.
  3. **Prototype:** five published networks from one bitstream, bit-exact on an FPGA, with the standard MFCC on the CIM.
- **F1 (right column):** the flow and the system in one picture.

### 2. Background and motivation (0.5 page)
- **Integer inference:** TFLite int8 arithmetic in three lines (zero points, per-channel multipliers, two roundings).
- **Bit-serial digital CIM:** 64 × 16 tiles, b input bits per pass, D = max(8, b).
- **Motivation from measurement (F2):** when only the front-end's MACs go to the CIM, it gains just 1.1×; data movement
  costs about 25× the compute; the CPU's work per decision falls from about 48 M cycles to 264 only once the whole
  pipeline is in hardware. So the flow has to model the whole pipeline, not the MAC array.

### 3. The flow: from a model file to an exact program (1.1 pages)
- **3.1 From the model file.** Parse operators, options and quantisation; the integer model per operator; the double-rounding requantisation
  reproduced bit for bit (rounding ties, saturation).
- **3.2 Proved bounds.** The accumulator bound and its use against int32, the engine's 48 bits and the depthwise unit's
  20 bits; ARM DS-CNN-M needs exactly 20.
- **3.3 The front-end** (one paragraph): the standard MFCC in exact integers on the CIM (four-step FFT with a block
  exponent, mel and DCT as tiles); worst-case widths, so it is exact for any input.
- **3.4 Mapping.** Row and column tiles, depthwise on the digital unit or on block-diagonal tiles, activation words;
  capacity checks; the sequencer program written by the flow.
- **The reference has to be named.** Anomaly detection equals TFLite **Micro**; desktop TFLite differs from it in 222 of 81.3 M values (a
  single-precision scale product). One sentence: TensorFlow's own runtimes disagree, so equality must be shown.
- **T1:** the ten models: operators, inputs checked (real or random), bounds, tiles, predicted cycles where the flow has a rule, and what does not fit. ARM
  DS-CNN-M and L go here [P]: 146 and 473 tiles, 160,777 and 421,116 cycles; they exceed the tiles and the activation memory. Say that person
  detection and the streaming wake word were checked on 10 and 32 random inputs only.
- **F3:** an exactness matrix (models × layers, all equal) beside accumulator bits per layer against the three limits.

### 4. Cycles predicted before the hardware (1.2 pages; the lead)
- **4.1 Cycle rules.** A pass starts when its input vector is complete (words gathered one per cycle), the engine is ready, and the previous pass
  started at least 9 cycles before; then the requantisation drain and fixed latencies (`docs/NET5_DESIGN.md`). Fixed-function sequencer: CIM
  layer = passes × D + overhead; depthwise on the unit = groups × positions × 9 + 10. Energy unit costs [E].
- **4.2 Validation (F4), in this order:**
  - **ARM CNN-S, a new hardware mode.** Program and cycles from the flow, frozen before that mode's RTL: 46,002 against 46,002 in every layer at the
    first RTL attempt (22,446 / 23,076 / 324 / 102 / 54). Its first layer gathers 40 words per pass, so the gather, not the engine, sets
    its pace: the first such layer. Board: all 100 runs = prediction + K (`docs/NET5_RESULTS.md`).
  - **ARM DNN-S, a model file the flow had never seen.** 990 against 990 in every layer; board: all 80 runs = prediction + K, K fixed in system
    simulation beforehand. Same operator and pacing as anomaly detection: say so in the text.
  - **Anomaly detection:** 2,756 against 2,756, every layer, rule frozen before the RTL; board: 200 runs, in three parts.
  - **DS-CNN and ResNet8:** 67,789 against 67,789 in every layer, with five access counters equal; 155,811 against 155,814 in total, with single operations off by up to 10
    cycles that partly cancel (say so; allowances for the additions and the last layer). The proved formulas give all 14 operations, with three constants read from the finished RTL: say "proved", not "predicted first".
- **4.3 Is the full rule needed? (part A of the ablations, in F4)**
  - Passes × 9 is −38 % on CNN-S, −16 % on DNN-S and −13 % on anomaly detection, but within 0.4 % in total on DS-CNN and ResNet8, whose last
    layers it still misses by 79 to 90 %. **Say this before a reviewer does.**
  - Without the gather term, CNN-S's first layer comes out at 5,077 cycles instead of 22,446. Without the engine-spacing term, ResNet8 is 19.5 % low.
  - One term, the bank-release wait, never changed a count in these networks: report it.
  - **Every layer shape, RTL simulation (two sentences and the W4 result).** 957 convolution shapes, 6,032 dense shapes, 400 random programs: all 26,450 counts equal. This is
    soundness, not novelty (`docs/SWEEP_RESULTS.md`).
  - **Machine-checked proof (one paragraph).** The RTL keeps the contract in every cycle, for every legal program of every mode and all data; two solvers; six broken versions refuted, including
    the one the sweep missed (`docs/FORMAL_RESULTS.md`). **The formula as the section's only equation:** cycles = (n − 1) × max(9, w) + w + 37, proved for all 1,557,380 legal convolution and dense layers, from the
    compiler's number to `busy_o` (`docs/FORMAL_COUNT_RESULTS.md`, `docs/FORMAL_NET2_RESULTS.md`); additions, pooling and ResNet8's final layer have one constant each. One sentence on change 6: a wrong RTL whose total and outputs are
    all correct, caught only by the check of every cycle. With 8 words per pass it is 9n + 36, which explains where passes × 9 works and where it fails. Induction on RTL is standard: no novelty claim for the technique.
    **The keyword-spotting sequencer (two sentences):** same form, (n − 1) × 9 + w + c + ⌈r / 2⌉ with c = 22 on the engine and 9 on the digital unit, proved for every input and setting (`docs/FORMAL_SEQ_RESULTS.md`); the audio can change the time
    in one place only, and the longest decision is 72,505 cycles, 89 % of a 20-ms hop. Second method, one sentence: two runs with the same settings are proved equal in every cycle, so 84 simulated runs stand for all. OSDI 2024
    lists checking its interfaces against RTL as future work.
- **4.4 The test can fail.** Five of six broken RTL versions were caught in the sweep; the sixth, one idle cycle after a dense vector, cannot change a count, so that frozen gate failed: say it.
  Changing one number of the contract predicted every count of the RTL changed the same way, six variants × 13,225 counts (exploratory). In CNN-S, a sequencer with one idle cycle after every vector still gives correct outputs, but costs CNN-S's first layer 559 cycles and
  its second none (8 words + 1 still fit in a 9-cycle pass). Only a gather-paced layer can catch a wrong gather timing.
- **4.5 Model-guided design (F5):** three ways to run the depthwise layers priced before RTL, acceptance limits frozen, the chosen unit built, RTL equal to the prediction:
  −37 % modelled power at the low-power mode [E].

### 5. Implementation (0.5 page)
- **X-HEEP CV32E20 and the CIM endpoint:** 128-tile engine, hardware MFCC front-end, two sequencers (fixed-function for
  the DS-CNN; descriptor-driven for ResNet8, anomaly detection, DNN-S and CNN-S, with the general convolution mode as a
  build parameter: +341 LUT, +197 FF in the SoC build, cell for cell unchanged when off), depthwise unit.
- **FPGA:** Nexys A7-100T at 15.36 MHz, real time down to 4.096 MHz. Resources folded into T2.

### 6. Evaluation (1.5 pages)
- **6.1 Does exactness matter? (part B of the ablations, T3; 0.45 page).** Arithmetic shortcuts against the exact integer model, which equals
  TensorFlow Lite on all 87,948 real inputs.
  - **Rounding:** dropping it changes 2.4 to 17 % of decisions on all eight models; rounding once instead of twice, 0.5 to 2.6 %.
  - **Multiplier:** 16 bits instead of 32 change 0 to 1 %; single-precision scales, at most one decision per model.
  - **Accumulator:** one bit below the proved width changes no output on these inputs; two bits cost ResNet8 1.2 points.
  - **Wording:** "changed decisions", never "lost accuracy": DS-CNN-M is 2.8 to 3.4 points *more* accurate without rounding on these clips. The value of exactness is that
    the published model's behaviour, and its published evaluation, carry over.
  - **Disclose:** the first scoring fed ARM's three DS-CNNs at the wrong input scale; the corrected scoring was decided afterwards and is exploratory; both are in the
    artifact, and the conclusion is the same (`docs/ABLATION_RESULTS.md`). Three of six written predictions failed: say it once.
  - **Leave out** the noise results, or state that the levels come from no chip.
- **6.2 System results (T2) [M]:**
  - one bitstream runs five published networks bit-exact on the board (anomaly detection in three parts);
  - network cycles on the board 67,856 (DS-CNN) and 155,882 (ResNet8); CPU 264 cycles per decision;
  - 1,108× / 1,459× fewer cycles than TensorFlow Lite Micro's **reference kernels** on the same core, and 706× fewer than our own faster C code (DS-CNN). Give both: no
    optimised TFLM kernels exist for this core;
  - FPGA LUT / FF / BRAM.
- **6.3 Energy by decision rate (F6) [E]:** 20 ms, 40 ms, 320 ms, stacked by component. Network dynamic energy dominates at 20 ms (67 %); leakage dominates at
  320 ms (73 %, CIM periphery 32 %). Replace with synthesised numbers if the TSRI flow is available. **State in the text** that in this model the CIM
  and an equally optimised conventional MAC engine are about level.
- **6.4 Threats to validity:**
  - energy is a model; FPGA, not silicon;
  - one author wrote the rules, the RTL and the sweep (rules frozen first). CNN-S's RTL was written after the rule, to the same timing contract, so it shows the rule stays exact for a
    new mode built to that contract, not that it predicts independently designed hardware;
  - DNN-S is in a regime the rule had already seen;
  - no accuracy for CNN-S and DNN-S (inferred audio features); five networks, three tasks.

### 7. Related work and conclusion (0.45 page)
- **T4, capability comparison** (not records): platform, front-end on CIM, model kept unchanged, outputs checked against an
  outside reference, cycles predicted before RTL, host. Rows:
  - **EPIC (ESSERC 2025), the closest work;** Li et al. (TCAS-I 2026), which changes the networks; iMCU (JSSC 2024); DIANA + HTVM;
  - Jia (ISCAS 2022); Fu (TVLSI 2026); CIMR-V (ISCAS 2024); Shan (ISSCC 2020);
  - HopCIM.
- **Exact cycle formulas for a keyword-spotting accelerator, the closest result:** UltraTrail (TCAD 2020), the formula, for a design without stalls; order relative to the RTL not stated; HANNAH (DSD 2022): "no deviation" on six networks for UltraTrail; Lübeck et al. (TECS 2025): 22,484 against 22,481
  cycles. **Must be cited next to our zero-error claim.** Difference: shown on a few networks, not proved for every layer; their own, not published, networks in HANNAH; no hardware run.
- **Proofs of timing on RTL:** Holcomb et al. (MEMOCODE 2012, TCAD 2014), latency bounds of on-chip networks; IBM patent US 10699049, proved latencies in a performance model; Filament (PLDI 2023),
  cycles checked by types. Difference: bounds or single blocks, not exact counts for a class of layers.
- **Timing interfaces, the closest idea:** performance interfaces (HotOS 2023) and Latency Petri Nets (OSDI 2024). Distilled from finished RTL; 1.7 % average and below 10 % worst error on five
  accelerators. Their §6 says an interface could be written before the RTL and does not try it. **Position the paper here:** ours is written first and is what the RTL must meet.
- **Exact cycles from the program, on finished hardware:** Groq's TSP (ISCA 2020: "the exact latency of each layer", no predicted-against-measured table) and TauLang (2026). **Must be cited;**
  DNN-S and the shape sweep are in this class, so do not sell them as new. CNN-S is not: its hardware mode did not exist.
- **Exact before RTL, with the RTL generated from the model:** TPCS (TC 2026), Assassyn (ISCA 2025). Difference: our RTL is not generated from the model.
- **Approximate, before or without RTL:** Aladdin (0.9 % average), Mei et al. (DATE 2022, 94.3 % average accuracy), AutoDNNchip, ZigZag-IMC, DeFiNES, CiMLoop.
- **Real time:** DERCA (RTSS 2025) bounds operation times to within 0.8 % above the longest measured; DRAM makes them vary. Use it to say when exactness holds: all data on chip, no
  arbitration, timing independent of data.
- **gem5 digital-CIM model (SOCC 2026):** its 1.0 % is clock time per operation, computed from each chip's own clock. Never quote it as a cycle-count error.
- Evidence, page references and search log: `docs/gap/rq2_prior_art/` (third and fourth check). IEEE Xplore still to be searched.
- **Conclusion:** what a designer can now settle before writing RTL.

## Figure and table plan

| ID | Content | Data source | Status |
|---|---|---|---|
| F1 | Flow (TFLite → integer model → bounds → mapping → prediction → RTL / FPGA) over the system block diagram | `docs/FLOW.md`, `INTEGRATION.md` | **new drawing** |
| F2 | Bottleneck migration: CPU-active cycles per hop for configurations A–E (log scale) | `figures/out/fig1_cpu_active_per_hop` (`figures/figdata.py`) | exists; restyle |
| F3 | Exactness matrix and bounds bars | `model/flow_results/*.json` | **new**, from the flow |
| F4 | **The lead figure.** Cycles per layer: RTL, our prediction, and passes × 9, with CNN-S first and the gather-paced layer marked; a small panel with the total error per network | `model/flow_results/ablation_timing.json` | **new**; data exist |
| F5 | Design space of the depthwise layers: power at 320 ms and 40 ms for S, swap-in, feature-stationary, digital unit, against the frozen gate lines | `docs/DWSWAP_STUDY.md`, `model/dwu_rtl.json` | **new**; data exist |
| F6 | Energy by decision rate, stacked components | `research_discovery/20261126_post_dwu/analysis/standby_exp.out`, flow results | **new**; synthesis numbers if available |
| T1 | Ten models through the flow, with predictions for the shapes not built | `docs/FLOW.md` §2, `research_discovery/20261217_idle_cim/flow_new_models/` | extend the existing table |
| T2 | System results | `docs/DESIGNS.md`, `NET2_RESULTS.md`, `MLPERF_TINY.md` §9 | exists |
| T3 | Arithmetic shortcuts: decisions changed on eight models (rows S1 to S6b, S7) | `docs/ABLATION_RESULTS.md`, corrected inputs for ARM's DS-CNNs, marked | **new**; data exist |
| T4 | Capability comparison | `docs/NOVELTY_SYSTEM.md` §3a, `docs/gap/LIMITATIONS.md` §1b | extend: add EPIC and Li et al. |

The old T3 (predictions for unbuilt shapes) moved into T1.

## Before writing (in order)
1. **Advisor meeting:** venue, TSRI access, authorship, title.
2. **Related work:** IEEE Xplore search with the eight queries in `docs/gap/rq2_prior_art/`. *Rethink the lead if a paper already has it.* (The seven closest papers are read in full.)
3. **TSRI synthesis** of the digital logic, if available, replacing F6's assumed leakage.
4. **Two tests that turn the examples into a general statement:**
   - ~~*every layer shape*~~ **Run 2026-12-19** (`docs/SWEEP_RESULTS.md`): all 26,450 cycle counts exact (957 convolution shapes, 6,032 dense shapes, 400 random programs). Its
     check of the test itself (W4) failed: 5 of 6 broken RTL versions caught, the sixth cannot change a count. Always report both. For the text: changing one number of the
     contract predicted every count of the RTL changed in the same way (exploratory);
   - *hardware written by someone else* (`docs/INDEP_GATES.md`, draft): a second person builds the sequencer from `docs/SEQ_SPEC.md` alone. It answers the main threat in §6.4.
   If the second passes too, the lead claim becomes: **one write per cycle and five latencies fix every cycle**, for any layer the modes accept, also in a second person's hardware.
5. ~~Measure what prediction saves~~ **Done 2026-12-19, and it is not an argument for the paper:** for CNN-S the flow takes 1.8 s, one RTL simulation run 0.2 s (6.6 s to build the
   simulator); a bitstream takes 33 minutes (`model/flow_results/prediction_cost.json`). Prediction saves having to write the RTL first, not simulation time. **Claim no speed-up.**
6. **Spoken run at 320 ms; re-freeze the evidence.**
7. **Draft:** §4 first (the lead), then §3, §6, §1, §2, §5, §7.
8. **Anonymise:** no names or repository links, and cite the gate commits only after review.

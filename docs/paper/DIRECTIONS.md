# Paper direction (2026-12-17, third version: after reading five papers in full; evidence updated 2026-12-18, CNN-S included)

Status: advice. Nothing is frozen, and no RTL should start from this file.
Labels: [M] measured in RTL or on the board, [E] energy-model estimate, [P] prediction.

**Student's decisions, 2026-12-17:** no paper whose main result may be "CIM does not win"; the other MLPerf Tiny networks may be
used, including as a second application.

## 1. Recommended story

**Question:** can the outputs and the cycle count of a digital compute-in-memory (CIM) accelerator be fixed from the published
model file, before any hardware is built?

**The lead has moved.** "Published networks run on digital CIM" is no longer new: EPIC does it in silicon (section 4). What no paper
found reports is *showing* that the outputs are equal, and *predicting* the cycles before the RTL.

| Claim | Evidence |
|---|---|
| **1. Outputs shown equal, not assumed** | 8 published models equal TFLite's reference kernels, operator by operator, with no flow code changed for the last three. One known exception, explained below. In RTL: 4,890 speech clips, 10,000 images, 50,608 machine-sound windows, 6,890 DNN-S and 6,890 CNN-S inputs, all exact; on the board: all five networks, from one bitstream [M] |
| **2. Cycles predicted before the RTL** | Predictions committed before the RTL: 67,789 against 67,789 for keyword spotting, 155,811 against 155,814 for ResNet8, and 2,756 against 2,756 for anomaly detection, in every layer [M, RTL simulation] (`docs/AD_RESULTS.md`). **Blind, from the flow:** for ARM's DNN-S, a model file it had never seen, the flow wrote the hardware program and predicted 990 cycles before the network ran: 990 against 990 in every layer in RTL, and on the board all 80 runs = prediction + a constant fixed beforehand [M] (`docs/NET4_RESULTS.md`). **In a new regime:** for ARM's CNN-S, which needed a new convolution mode, the flow predicted 46,002 cycles before that mode's RTL: 46,002 in every layer at the first RTL attempt, including the first gather-paced layer; board: all 100 runs = prediction + a constant fixed beforehand [M] (`docs/NET5_RESULTS.md`) |
| **3. A complete device** | Standard MFCC computed exactly on the CIM, and the CPU idle during inference, on the FPGA board [M] |

**Weak point of claim 2:** the predictions came from separate schedule scripts, one per sequencer (`model/dwu.py`,
`model/resnet_sched.py`, then `model/ad_sched.py`), not from one general flow. Since 2026-12-18 the flow computes all three from the
model files alone (`hopcim_flow.py --self-check`, `docs/FLOW.md` §3.5), operation by operation equal to the frozen predictions. This
was written after the results, so it shows the predictions are mechanical, not that the flow predicted them. Two sequencers still
have two rules, and the `cim_gseq` rule was exact before RTL on one network (anomaly detection); since then on two more (DNN-S, CNN-S),
both predicted by the flow itself.

**Update 2026-12-18: the flow has now predicted a network blind.** Given ARM's DNN-S (`docs/NET4_GATES.md`, frozen `3365898` before any run),
the flow wrote the program and the cycles; both held at the first attempt, in RTL and on the board (`docs/NET4_RESULTS.md`). **What remains
weak:** DNN-S has the same operator and the same pacing as the anomaly detection network (8 words or fewer per pass, paced by the engine),
so it tests the flow's path from a model file to a program, not the cycle rule in a new regime. The rule's gather term (a pass waits for
its words, one per cycle) has never decided the pace in any built network: no row tile so far gathers more than 9 words. ARM CNN-S
would: its first convolution gathers 40 words per pass. Draft gate: `docs/NET5_GATES.md` (needs a general convolution mode in `cim_gseq`).

**Update, later 2026-12-18: the rule held in the new regime.** CNN-S's gate (`docs/NET5_GATES.md`, frozen `564b986` before any RTL of the
convolution mode) passed in full: the first RTL gave 46,002 against 46,002 in every layer, including c0, the first layer paced by the gather
(22,446 cycles), and the board gave prediction + K in all 100 runs (`docs/NET5_RESULTS.md`). A broken variant with one idle cycle per vector
cost c0 559 cycles and c1 none, so only a gather-paced layer tests the gather term. **What remains weak:** one author wrote the design note,
the rule and the RTL, and the RTL was written after the rule to its timing contract. This shows that a rule written at the level of that
contract stays exact for a new mode built to it, not that it predicts hardware designed without it. The audio features for CNN-S are inferred
(87.5 % against ARM's 90.18 %), so no accuracy is claimed.

Person detection and the streaming wake word were checked on 10 and 32 random or extreme inputs only. No accuracy is claimed for
them. Reports: `research_discovery/20261217_idle_cim/flow_new_models/`.

**The exception, found on real data (2026-12-17).** On 48,608 windows of real machine sound (the benchmark's 248 official recordings), the anomaly
detection model equals TFLite **Micro** in all 31,109,120 output values, but differs from **desktop** TFLite in 222 of 81,272,576
values, each by one step.
The cause: for fully connected layers with one weight scale, desktop TFLite multiplies two scales in single precision, and TFLite
Micro and HopCIM in double. In this model that changes the output for one accumulator value, -88337. The 32 random inputs had missed it.
- Checked over every reachable accumulator value: six of the other seven models **cannot** be affected. That includes both networks
  in RTL (the keyword network and ResNet8), so those results stand. ARM's large DS-CNN has one such value too (-171706); its own
  check saw no mismatch.
- The paper must name its reference: **TFLite Micro**, the runtime of the benchmark's own reference submission.
- It also helps claim 1: TensorFlow's own two runtimes disagree on a benchmark model, so equality has to be shown.
Scripts: `research_discovery/20261217_toycar/` (`tflm_check.py`, `multiplier_precision.py`, `accumulator_values.py`).

**What the paper must not claim:**
- the first published network, or the first keyword spotter, on digital CIM (EPIC, Li et al.);
- that CIM uses less power than a conventional engine (section 3). If the paper reports power, it should state that
  comparison in its limitations.

## 2. Second application

| | Anomaly detection (machine sounds) | Streaming wake word | Person detection |
|---|---|---|---|
| Different from keyword spotting? | **Yes** | Little | Yes, but needs a camera |
| Weight tiles for the network (128 today, 8 of them for the front-end) | 266 | 45 | 202 |
| Network cycles [P] | 2,756 (generic sequencer) | 13,843 | 250,489 |
| Missing in hardware | 2.1 x the tiles; a general fully connected operation | Depthwise kernels 3, 5, 10 and 15 x 1 | Tiles, activation memory, stride-2 depthwise |
| Board | Not in one piece with today's build (see below) | Likely | No |

**Anomaly detection on the board (estimates from the ResNet8 build's report, not built).** The limit is the FPGA's block RAM (135), not the CPU memory
that `AD_GATES.md` names: the debugger could write the weights straight into the tiles (not tried).
- *Whole network, 272 tiles:* does not fit. Measured out of context, the endpoint alone takes 134 of 135 block RAMs, because Vivado rounds the weight banks up to 128. An
  earlier estimate here (133.5 for the whole system) assumed 80 for them and was wrong; reaching 80 would need the weight memory split by hand.
- *In three parts on today's 128 tiles* (d0 to d3, d4 to d8, d9), reloading the weights in between: the endpoint takes 65.5 (measured out of context), so about 101.5 for the system
  with 128 KiB of CPU memory. It can show exact outputs and the cycles of every layer on real hardware, but not one uninterrupted inference. **Preferred.** Draft gate:
  `docs/AD_BOARD_GATES.md`; it first tries 256 KiB (about 133.5), so that all three networks share one bitstream.

**Recommendation: anomaly detection**, in the flow and in RTL simulation. EPIC and Li et al. already run this task in silicon, so
**the application itself is not new**. Its value is as a blind test: the flow's cycle rules were set on other networks, and a match
on a network they have never seen is much stronger evidence. It is also always-on audio, so it fits the same device, and it uses only
fully connected layers, which a CIM tile computes directly. Its features (128 mel bands) differ from HopCIM's MFCC, so the claim
would cover the network, not the front-end.

## 3. The two "CIM wins" stories that were tested and failed [E]

Scripts and outputs: `research_discovery/20261217_idle_cim/` (`two_sided.py`, `regret.py`, `regret2.py`, `.out`). Exploratory.

**a. "CIM beats a conventional engine."** Both sides were optimised per network and per decision period, with compute logic gated.
Values are conventional power / CIM power; above 1, CIM wins.

| Network | Fastest period | Slowest period |
|---|---:|---:|
| Keyword spotting | 1.08 (20 ms) | 0.94 (1 s) |
| Streaming wake word | 1.01 (20 ms) | 0.85 (1 s) |
| Anomaly detection | 1.06 (32 ms) | 0.85 (10 s) |
| ResNet8 | 0.89 (100 ms) | 0.80 (10 s) |
| Person detection | 0.90 (100 ms) | 0.86 (10 s) |

- CIM is 6-8 % ahead for keyword spotting at 20-80 ms and level at 320 ms. That is inside the model's error.
- The result depends on one number, the energy of a digital MAC. With Aladdin's 0.62 pJ instead of 0.05 pJ, CIM is 2.4 x ahead at
  20 ms. But 0.05 pJ uses the same gate energies as the CIM's adder trees, so it is the fair choice.
- Never gated, the conventional engine wins by more: 0.68 for keyword spotting at 320 ms.
- Limits: up to 16 tiles per compute block; partial-sum storage is not charged when a layer is computed tile by tile, which favours
  the CIM on ResNet8 and person detection.

**b. "Designing the CIM for its decision rate saves power."** Against a CIM chosen for minimum energy, the saving looks large
(1.95 x for keyword spotting at 320 ms, gated). That opponent is too weak: it gives every tile its own compute block. A designer who
also counts area lands within 0-14 % of the best design when gated, and 0-22 % when not. **Not a contribution.**

Useful by-product: today's design (16 columns, 16 tiles per block) is within 6 % of the best keyword-spotting CIM when gated, and
within 22 % when not.

## 4. Novelty after reading the closest papers

| Work | Has | Does not report |
|---|---|---|
| **EPIC**, ESSERC 2025 (full text) | Digital CIM and RISC-V in silicon; TFLite files of all four original MLPerf Tiny models, at the reference sizes; DS-CNN in 0.41 ms and 18.56 uJ | Accuracy of any network; output equality; a cycle prediction; a front-end. The CPU still does some layers |
| **Li et al.**, TCAS-I 2026 (full text) | Digital CIM and MAC core in silicon; all four original tasks | It **changes the networks**: an LSTM replaces the DS-CNN, and some weights drop to 6 or 7 bits (-0.39 % on ResNet8) |
| HTVM, MATCH (full text) | Compilers for MLPerf Tiny networks on mixed hardware | HTVM changes the DS-CNN's first filter for DIANA |
| 3LA; Bolt (arXiv 2609.30651); ShiftQAT (arXiv 2610.21695) | Check accelerator numerics end to end, or verify mappings formally | Bit-serial digital CIM |

**Main risk:** a reviewer may say that digital CIM with TFLite's rounding is exact by design, so EPIC is exact too. That is probably
true. Claim 1 alone is therefore weak, and **claim 2 has to carry the paper**.

ICCAD is realistic, not certain. The paper has no new mechanism and no silicon.

## 5. Next steps, in order

1. **Show the professor claims 1 to 3 and the EPIC comparison.** Ask for TSRI synthesis access at the same time.
2. **Run anomaly detection on its public test set** in the integer model. *Stop if its score differs from TFLite's.*
   **Done (2026-12-17), no stop.** All 248 official recordings: **AUC 0.862** (unverified; target 0.85), equal to desktop TFLite's
   AUC, and every output equals TFLite Micro's. It fell inside the range predicted before the last 67 recordings were scored (0.857 to 0.866).
   This is the network with the benchmark's own features, in the integer model: no RTL yet. Data: 181 recordings from Zenodo, 67 from a
   Hugging Face copy whose checksums equal those 181 (`research_discovery/20261217_toycar/`).
3. **Freeze a gate document:** outputs, cycles per layer and pass rules, committed before any RTL. *Student approves it.*
   **Frozen (2026-12-17, commit `cfd1a4b`): `docs/AD_GATES.md`.** It names the generic sequencer (`cim_gseq`) and applies the rule frozen for ResNet8, no
   constant changed: **2,756 cycles**. The earlier 3,224 assumed the keyword sequencer's rule and is withdrawn.
4. **Build it in RTL simulation** and compare. **Done (2026-12-17): all six gates pass, cycles exact in every layer** (`docs/AD_RESULTS.md`).
5. **Synthesise** the digital logic for area and power. This replaces the two weakest numbers, MAC energy and leakage.
6. **Search IEEE Xplore** (student) for "compute-in-memory" with "bit-exact", "cycle-accurate" and "MLPerf Tiny". *Rethink if a
   paper already has claim 2.*
7. **Write.** ICCAD 2026 closed on 14 April, so plan for a similar date in 2027.
8. **A network the flow has never seen.** **Done (2026-12-18):** ARM DNN-S, all seven gates pass, 990 against 990 in every layer, on the board
   too (`docs/NET4_RESULTS.md`). Weak as a test of the cycle rule (see the update in section 1).
9. **The rule in a new regime:** ARM CNN-S, gather-bound first layer. **Done (2026-12-18):** gate frozen `564b986` before any RTL of the
   convolution mode; all seven gates pass, 46,002 against 46,002 in every layer, on the board too (`docs/NET5_RESULTS.md`). Three weeks
   inside its time box (2027-01-08). One bitstream now runs five published networks exactly.

## 6. Search limits

13 topic queries over 4 databases (52 calls) and 185 citing records. Semantic Scholar failed on 12 of 13 queries, IEEE Xplore was
not searched, and most evidence is abstracts read by one reader. The five papers the student supplied on 2026-12-17 were read in full
(`docs/gap/LIMITATIONS.md`, section 1b). Logs: `docs/gap/directions/`.

## 7. Venues

| Venue | Fit | Date |
|---|---|---|
| ICCAD 2027 | **Best** | Not announced; 2026 closed on 14 April |
| ASP-DAC 2028 | Good second target | Not announced; 2027's full papers closed on 18 July 2026 |
| ISCA, HPCA | **Not realistic with this evidence:** no new general mechanism, no silicon | HPCA 2028 expected about July 2027 |

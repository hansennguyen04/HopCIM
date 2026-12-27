# What HopCIM needs for a publishable novelty claim (2026-12-15)

Basis:
- the gap search and limitations appraisal (`docs/gap/LIMITATIONS.md`, `docs/gap/limitations_matrix.csv`, 59 papers);
- `docs/NOVELTY_SYSTEM.md` and `docs/LITERATURE_REVIEW.md`;
- the existing pitch (`PITCH.md`, `OUTLINE.md`).

Target: ICCAD 2027, deadline expected mid-April 2027.

Status: advice to the student, not a decision. Nothing here changes a frozen gate.

**Superseded in part on 2026-12-17 by `DIRECTIONS.md`.** The second search found 3LA, Bolt and ShiftQAT close to the
"cost of exactness" study (step 2), so the statement below that no paper has it is too strong. It is now a supporting
result. The lead story is the exact flow of `PITCH.md`, now on eight published models.

## 1. Where the novelty stands

**Every single feature already exists in prior work:**

| HopCIM feature | Prior work that already has it |
|---|---|
| Digital SRAM CIM running KWS | On-chip-training KWS chip (TVLSI 2025); EPIC (ESSCIRC 2025) |
| RISC-V host with digital CIM, published models through TFLM | iMCU (JSSC 2024, silicon) |
| Exactness to the chip's own model | Fu et al. (TVLSI 2026) |
| Front-end on the CIM, FFT on CIM | Jia et al. (ISCAS 2022, simulated); CSIFA, SHIFFT, ReFFT, FourierPIM |
| Sharing hardware between front-end and network | Fu et al. (one FFT core) |
| Depthwise on a digital unit beside the CIM | Garofalo et al.; DIANA; DARKSIDE |
| Wake-up, inference skipping, power gating (HopCIM-AP) | nvSRAM always-on SoC (TCAS 2024); Dong et al. |

**What is left is a combination.** Among the papers found, none states all of these together:

- the published, pretrained int8 KWS model (DS-CNN), run unchanged;
- bit-exact to an outside reference (TFLite's reference kernels);
- the standard MFCC computed exactly on the CIM;
- no CPU during inference;
- a live microphone on a board.

**The combination has weak points:**

1. **"Integer digital hardware is exact by definition."** A reviewer can say this. An empty column only shows that
   nobody *claims* exactness, not that exactness is hard.
2. **"Integration, not research."** A list of features is an engineering result unless it teaches something that
   carries over to other designs.
3. **No silicon, no synthesized power.** Every energy number is an [E] model estimate on an FPGA design, compared
   against papers that measured silicon.
4. **The search has holes.** It missed iMCU and Fu et al. (5 of 7 known papers found), and IEEE Xplore was not
   searched. A gap may be an artefact of the search.

**Correction to the chat answer of 2026-12-15.** I said iMCU "may already close" the unchanged-model gap. The
full-text notes say otherwise: iMCU runs MLPerf Tiny ResNetv1 and a 4-keyword tiny-conv model through TFLM, but
it states neither unchanged int8 weights nor exactness. It also has no DS-CNN and no MFCC. It is coded P, not Y.
`NOVELTY_SYSTEM.md` had already narrowed the claim because of it ("say KWS").

## 2. Recommended paper claim

Make the paper a **methodology paper**, which fits ICCAD's audience. Working title, as in `PITCH.md`: *Exact by
Construction*. Three contributions:

1. **The flow.** It takes a TFLite int8 model, proves the accumulator bounds, maps the model onto the CIM, and
   shows tensor-by-tensor equality on 5 published models. The RTL is bit-exact on 3 models and the board on 2.
2. **Validated prediction.** Cycle prediction equals the RTL (67,789 cycles; ResNet8 within 0.002 %). Power
   prediction is checked against synthesized power once step 3 is done. The prediction drives pre-registered
   design-space exploration (the depthwise unit chosen over swap-in).
3. **The cost of exactness, measured** (new, step 2). What each common deployment shortcut costs in accuracy and
   decision flips, against what exactness costs in area and energy. This turns "exact" from a property into a
   finding.

## 3. Actions, in priority order

| # | Action | Why | Cost | Depends on |
|---|---|---|---|---|
| 1 | **Close the related-work threats:**<br>• read the full texts of EPIC, the on-chip-training KWS chip and the 9.7 µW streaming chip;<br>• search IEEE Xplore with queries A1–A4 and B1–B3;<br>• rerun Semantic Scholar with an API key. | Decides whether the "unchanged model" and "exact" claims survive. Do it before any new experiment. | ~1 week | Student's institutional access |
| 2 | **Measure the cost of exactness** (model only, no RTL):<br>• across the 5 models, apply common shortcuts: narrower accumulators, approximate requant (POT/c0 from the approximate-KWS study), the HTVM 7×5 first-filter change, an analog-noise model;<br>• report accuracy and decision-flip rate on real audio;<br>• report the area and energy price of exactness (for example, requant is 37 % of network energy [E]). | The only contribution here that no paper has. If some shortcuts turn out free, that is the result ("these are free; these flip decisions"). The case for exactness then becomes verifiability: published accuracy carries over without re-evaluation. | 2–3 weeks | A frozen gate document before scoring (standing rule) |
| 3 | **Synthesize the digital logic with TSRI libraries** for real area and power. Compare against the [E] model. | Removes the first rejection reason ("no power"). It also gives a cost model checked against synthesis, which no paper in the matrix reports. | Unknown | Advisor (TSRI access) |
| 4 | **Measure the false-alarm rate on live audio on the board**, under a protocol frozen before recording. | Only 2 of 59 papers report false alarms, and 3 test with a live microphone. Reuses the board and the recording setup. | ~1 week | Student runs the board |
| 5 | **Open-source the flow** (student's choice, at submission or camera-ready). | Only 2 of 59 papers have open artifacts; helps an artifact badge. | Low | Student decision |

Timeline: step 1 in December 2026, step 2 in January 2027, steps 3–4 in January–February, writing in March,
submission in mid-April.

## 4. What not to do or claim

- **No new mechanisms for this paper:** HopCIM-AP, HopCIM-Pipe, approximation, depthwise variants. Their novelty
  is already limited by prior art. They stay in the thesis.
- **No "first …" claims:**
  - not "first digital SRAM CIM for KWS";
  - not "first CPU-free CIM KWS";
  - not "first published model on digital CIM" (iMCU);
  - not "front-end on CIM" without the qualifiers "standard MFCC, exact, feeding an unchanged network".
- **No unqualified power, speed or accuracy comparison with silicon chips.**
- **No claims about** the depthwise split, power gating, or exactness as such (Fu et al.).

## 5. Confidence

- The gap matrix was coded by one person (Claude), mostly from abstracts, with a search known to miss papers.
- Step 1 can change this plan. If EPIC runs unchanged MLPerf Tiny models bit-exactly, contribution 1 shrinks to
  "the flow, plus the proof, plus KWS with the MFCC". Contributions 2 and 3 then carry the paper.

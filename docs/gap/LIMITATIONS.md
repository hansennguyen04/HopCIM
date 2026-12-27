# Limitations appraisal and candidate gaps (2026-12-15, updated 2026-12-17)

**Update 2026-12-17:** five papers were read in full (section 1b). One combination that looked like a gap is now closed, and
the remaining gap is narrower. Counts below are the updated ones.

Input: `sources.csv` (511 records from the 2026-12-14 search, see `README.md`).
Output: `limitations_matrix.csv` (one row per paper, 19 properties, each as `code: note`, plus stated and
unstated limitations), `limitations_tables.md` (the same as readable tables, generated), this file (the reading).
Scripts: `collect_abstracts.py` (texts used, `appraisal_texts.json`; extra DOI lookups in `abstract_lookups.csv`),
`appraise.py` (codes, notes, CSV, tables, column counts).

## 1. What was appraised, and how

- **Papers.** 60 in all: 57 of the 511 search records, plus 3 the search missed.
  - From the search:
    - the 31 screened as core (CIM for KWS; RISC-V SoCs with CIM);
    - 26 related records whose group bears on a HopCIM claim (KWS chips, KWS FPGA, KWS front-end, RISC-V KWS,
      DIANA/HTVM, CIM papers that use KWS as a benchmark, neuromorphic).
    - The other 454 are off-topic, or are CIM/NMC/tool papers with no KWS and no RISC-V host. They cannot speak to
      any of the properties below.
  - Missed by the search (rows M1 to M3; sections 1a and 1b): iMCU (JSSC 2024), Fu et al. (TVLSI 2026) and Li et al.
    (TCAS-I 2026).
- **Evidence.**
  - 46 papers: the abstract only.
  - 5 papers: abstract plus full text that was already read for `figures/lit_data.py` (Dong JSSC 2025, CIMR-V,
    RV-Flash, HTVM/DIANA, the KWS-CIM eDRAM macro).
  - 2 papers: title only (no abstract anywhere: RV-CIM LNCS 2026, EchoChat).
  - 2 papers: full text only, coded from the notes in `docs/NOVELTY_SYSTEM.md` (iMCU, Fu et al.).
  - 5 papers: full text read on 2026-12-17 (section 1b).
- **Coder.** One coder (Claude), not blinded to HopCIM. No second coder, so there is no agreement statistic.
- **Codes:**
  - **Y**: the text states the property is present.
  - **P**: partly present.
  - **N**: the text states it is absent, or the design excludes it (for example, an analog macro cannot be
    bit-exact).
  - **?**: the text used does not say. **This is not evidence of absence.** Abstracts rarely mention exactness,
    open artifacts or model validation.
  - **-**: not applicable (for example, front-end columns for a paper with no KWS).
- **Stated vs unstated limitations.**
  - *Stated*: what the authors present as a limit, or as the problem they solve.
  - *Unstated*: what follows from their text but is not called a limit. Examples: "energy is per macro, not per
    system"; "the CPU stays in the loop"; "tested on the GSC test set only".
  - Unstated limits are the coder's inference, to be checked against each full text.

## 1a. Papers the search missed (added 2026-12-15)

I checked the search against the papers already read in full for `docs/NOVELTY_SYSTEM.md` and
`docs/LITERATURE_REVIEW.md`. Seven of them fall inside the 2024–2026 window and inside the scope. **The search
returned five of the seven and missed two:**

- **iMCU** (Lin et al., "iMCU: A 28-nm Digital In-Memory Computing-Based Microcontroller Unit for TinyML", IEEE
  JSSC 59(8), 2684–2693, 2024):
  - measured silicon: a RISC-V host with 32 KB of digital IMC, programmed through TFLite Micro;
  - runs MLPerf Tiny ResNetv1 and a 4-keyword tiny-conv model;
  - no DS-CNN, no MFCC, no statement of bit-exactness.
- **Fu et al.** (IEEE TVLSI 34(2), 568–578, 2026, DOI 10.1109/TVLSI.2025.3632791):
  - a 65 nm KWS chip, 12 classes, 108 nJ per inference;
  - the FFT core is reused for the network; no CIM;
  - the network is distilled from a DS-CNN teacher;
  - it states that the chip equals **its own** quantised model.

The search succeeded on 5 of the 7 known papers. Seven is too few to estimate recall, but it confirms that the
search has holes. The likely cause is the missing IEEE Xplore search and the Semantic Scholar failures. A gap read
from this matrix can be an artefact of the search, so any gap must be re-checked on IEEE Xplore before it is
claimed.

Effect of the two rows:
- **Mod:** iMCU adds a P (published models through TFLM; unchanged int8 weights not stated). Fu adds an N.
- **Ex:** Fu adds the first P (exact to its own model, not to an outside reference).
- **No empty column gains a Y.**
- The project's own `docs/NOVELTY_SYSTEM.md` already narrows HopCIM's claim because of iMCU: the claim is about
  the *keyword-spotting* model (the pretrained int8 DS-CNN, bit-exact, with a standard MFCC on the CIM), not about
  running a published model on digital CIM in general.

## 1b. Five papers read in full (2026-12-17)

| Paper | What the full text shows | Effect on HopCIM |
|---|---|---|
| **EPIC** (ESSERC 2025) | Digital CIM with a RISC-V host, in silicon. Takes TFLite files of all four original MLPerf Tiny models; their sizes equal the reference models (53, 325, 96, 270 KB). DS-CNN: 0.41 ms, 18.56 uJ. **No accuracy and no equality test for any network.** The CPU does part of the pooling; fully connected layers are not accelerated. No front-end | **Closest work.** Closes "published networks on digital CIM" |
| **Li et al.** (TCAS-I 2026) | Digital CIM plus a MAC core, in silicon, all four original tasks. **Replaces the keyword DS-CNN with an LSTM** and uses 6/7/8-bit weights (-0.39 % on ResNet8, -0.15 % on MobileNetV1). Chip checked against the authors' own software model | Closes "MLPerf Tiny tasks on CIM". Supports the point that networks are usually changed |
| **On-chip-training chip** (TVLSI 2025) | The digital CIM does training only. Keyword inference runs on a separate engine, with the authors' own binarised network | Not a competitor for CIM inference |
| **1.16 uW keyword SoC** (VLSI 2026) | Analog capacitor ROM, custom network, 89.5-92.1 %. Agrees with software by correlation (R > 0.995), not exactly | Far lower power than HopCIM's estimate; no exactness |
| **nvSRAM SoC** (TCAS-II 2024) | Analog CIM, ResNet-20, power from post-layout simulation. Attacks SRAM leakage with non-volatile cells; no study of decision rate | Prior art for the standby problem |

## 2. The properties (columns)

The four questions in the request map to these columns:

| Question | Columns |
|---|---|
| Model changed? | **Mod** (model used unchanged), **Ex** (bit-exact to an outside reference) |
| Macro-only energy? | **En** (system-level energy reported), **Si** (silicon), **Val** (cost model validated) |
| CPU in the loop? | **Host** (programmable host present), **NoCPU** (inference runs without the CPU) |
| Live input? | **Live** (live microphone), **Strm** (streaming input), **FEc**, **MFCC** (on-chip, standard front-end) |

Other columns:

- **KWS** (KWS run on hardware), **FEcim** (front-end on the CIM), **Dig**, **SRAM**, **Bench** (standard
  benchmark), **FAR** (false-alarm rate).
- **OCT** (on-chip training) and **Open** (open artifacts) are columns where HopCIM is weak or absent. They were
  added on purpose, so the matrix is not built only around HopCIM's strengths (see section 5).

## 3. Column counts (60 papers; HopCIM not counted)

| Property | Y | P | N | ? | - | Reading |
|---|---|---|---|---|---|---|
| Model used unchanged | **0** | 5 | 31 | 21 | 3 | Nobody *states* it; EPIC probably does it |
| Bit-exact to outside reference | **0** | 2 | 24 | 34 | 0 | **Gap**; partly a reporting gap |
| KWS on hardware | 22 | 7 | 9 | 7 | 15 | covered |
| Front-end on chip | 13 | 2 | 6 | 24 | 15 | covered |
| Standard MFCC | 3 | 3 | 14 | 25 | 15 | thin |
| Front-end on the CIM | **0** | 0 | 8 | 19 | 33 | Empty column, but see item 3: prior work exists before 2024 |
| Digital | 8 | 5 | 22 | 7 | 18 | |
| SRAM | 10 | 2 | 14 | 16 | 18 | |
| System energy | 20 | 10 | 10 | 20 | 0 | covered |
| Silicon | 28 | 3 | 16 | 13 | 0 | covered (HopCIM: FPGA only) |
| Host present | 24 | 0 | 12 | 24 | 0 | |
| Inference without CPU | 10 | 3 | 12 | 34 | 1 | covered by KWS ASICs; see the combinations |
| Live microphone | 3 | 2 | 6 | 34 | 15 | thin |
| Streaming | 4 | 0 | 0 | 41 | 15 | thin |
| Standard benchmark | 17 | 7 | 6 | 15 | 15 | covered |
| False-alarm rate | 2 | 0 | 0 | 43 | 15 | thin |
| On-chip training | 4 | 2 | 7 | 45 | 2 | covered (HopCIM: none) |
| Open artifacts | 2 | 0 | 0 | 58 | 0 | thin; mostly unreported |
| Cost model validated | 0 | 0 | 0 | **60** | 0 | **cannot be assessed** from abstracts; the five full texts report none |

### Empty columns: the candidate gaps

1. **Model used unchanged.**
   - No paper states that it runs a published model unchanged.
   - Five papers get partial credit:
     - **EPIC (ESSERC 2025): TFLite files of all four original MLPerf Tiny models, at the reference models' sizes.**
       "Unchanged" is not stated and no accuracy is given.
     - Dong et al. (JSSC 2025): DS-CNN architecture, retrained for 35 words.
     - iMCU (JSSC 2024, missed by the search): published MLPerf Tiny ResNetv1 and a 4-keyword tiny-conv model
       through TFLM; unchanged int8 weights and exactness not stated.
     - HTVM on DIANA: DS-CNN first filter changed to 7×5.
     - Charge-pump analog CIM chip (ASICON 2025): "retrainless", but the network is not named.
   - 31 papers change the model (quantisation-aware retraining, SNN conversion, custom networks).
   - **Reading:** do not claim "first published networks on digital CIM". A reviewer who knows EPIC would reject it.
2. **Bit-exact to an outside reference.**
   - The 24 N codes come from analog, charge or ReRAM designs (not exact by construction) and from papers that
     report an accuracy drop.
   - Digital CIM papers are "?", except Li et al., which is P (checked against its own software model). Digital CIM is usually exact to its own quantised model, but no paper says
     exact to an *outside* reference (TFLite, an MLPerf reference).
   - The other P is Fu et al. (no CIM): the chip equals its own quantised model, a custom distilled network.
     Exactness as such is therefore not new; only exactness to an outside, unchanged reference is open.
   - So this is a **claim gap and a reporting gap**, not proof that nobody is exact. The defensible wording is:
     "no paper found states bit-exactness against a published reference model".
3. **Front-end on the CIM.**
   - Every chip with an on-chip front-end runs it in a dedicated block: serial-FFT MFCC, a multiplier-free MFCC,
     ASAP-FE, or the Dong front-end. None runs it on the CIM array.
   - The matrix holds 8 stated N and no Y.
   - **This column is empty only because of the 2024–2026 window.** `docs/LITERATURE_REVIEW.md` (C3) already
     records earlier work:
     - Jia et al. (ISCAS 2022) run the mel and DCT on the array (simulated);
     - FFT on CIM is established (CSIFA, SHIFFT, ReFFT, FourierPIM);
     - Fu et al. reuse one FFT core for the front-end and the network.
     What remains open is narrower: the *standard* MFCC, computed exactly on the CIM, feeding an unchanged
     network.
   - It is also the narrowest. Running the front-end on the array matters only if it saves area or energy over a
     small dedicated block, and HopCIM has not shown that the saving is large. Treat it as a design choice to
     justify, not a headline.
4. **Cost model validated on hardware.**
   - All 60 papers are "?". Abstracts never say this, so the matrix cannot show a gap.
   - Do not claim it from this evidence.

### Thin columns

These columns have only 2–4 Y each, so they show weak coverage, not gaps:

- **Live microphone:**
  - Y: a FPGA NAS/GNN event-sensor system, a KWS SoC demo, and the 0.61 µW ASIC, which has a front-end for a
    passive microphone.
  - P: Dong, and the 7.5 µW chip (accented recordings, not live).
- **Streaming:** FeFET streaming CIM, DeltaKWS, the 9.7 µW chip, the FPGA NAS/GNN system.
- **FAR:** only the 1.73 nJ KWS + speaker-verification chip (ISSCC 2024 / JSSC 2025).
- **Open artifacts:** Acore-CIM and the FPGA NAS/GNN system.

Thin columns support statements such as "few papers report live-microphone or false-alarm results". They do not
support "none".

## 4. Combinations (where HopCIM's claim actually sits)

No single property is new. The candidate gap is a combination.

| Combination | Papers coded Y (P in brackets) |
|---|---|
| Digital CIM ∧ KWS on hardware | EPIC; Li et al.; OCT-KWS chip (its CIM does training only); (Dong; CIMR-V; HTVM/DIANA; iMCU) |
| Digital = Y ∧ SRAM = Y ∧ KWS on hardware = Y | EPIC; Li et al.; OCT-KWS chip. **This was empty on 2026-12-15 and is now closed** |
| Host present ∧ inference without CPU | Dong |
| CIM ∧ host ∧ inference without CPU | Dong; (Purdue DCIM thesis; CPU-CIM coordination SoC) |
| CIM ∧ live microphone | (Dong) |
| CIM ∧ standard MFCC | Dong |
| CIM ∧ model unchanged ∧ KWS on hardware | (EPIC; Dong; HTVM; charge-pump retrainless chip) |
| CIM ∧ streaming | FeFET streaming CIM |

Out of HopCIM's 8 claim properties (model unchanged, exact, KWS on hardware, front-end on chip, standard MFCC,
host, CPU-free, live), the closest papers score:

- **Dong et al. (JSSC 2025):** 4 Y + 3 P. This is the main competitor; it also has power switches and CIM
  wake-up. But its CIM runs only voice-activity detection; the KWS network runs on a dedicated accelerator
  (full text).
- **EPIC (ESSERC 2025):** 2 Y + 1 P (KWS on hardware, host, plus probably unchanged models). It is the closest digital CIM
  overall, and it is silicon.
- **iMCU (JSSC 2024):** 1 Y + 3 P (host, plus partial model, KWS and CPU-free). It is EPIC's predecessor, and has no
  front-end.
- **0.61 µW KWS ASIC (JSSC 2024):** 3 Y + 1 P. It has no CIM and no host.
- **9.7 µW KWS chip (2026):** 3 Y.
- **HopCIM:** 8 Y, but FPGA only. HopCIM scores N on silicon, P on energy (an [E] model, not a measurement), N on
  on-chip training and N on open artifacts (the repository is private).

**Candidate gap, stated carefully.** Among the 2024–2026 papers found, none *states* all of the following:

- digital SRAM CIM;
- a published KWS model run unchanged, bit-exact to the reference;
- the standard front-end on chip;
- inference without the host CPU in the loop;
- a live-microphone evaluation.

Dong et al. comes closest on the list, but its CIM does not run the network. iMCU is the closest digital CIM with a
RISC-V host. EPIC and the OCT-KWS chip, read in full on 2026-12-17, do not close this combination: neither reports exactness or
a standard MFCC.

## 5. Correction to an earlier statement

On 2026-12-14 I said that almost no paper does digital SRAM CIM for KWS. **That was wrong.** Two papers do:

- **On-chip-training KWS chip (TVLSI 2025):** all-digital bit-line CIM, 28 nm silicon, KWS (a 3-class private
  set).
- **EPIC (ESSCIRC 2025):** digital in-memory compute in a RISC-V MCU, running MLPerf Tiny models through TFLM.

Neither abstract claims an unchanged model plus exactness plus an on-chip front-end. The gap moves from "digital
SRAM CIM for KWS" to the combination in section 4.

Prior art for HopCIM-AP:

- The always-on AI-IoT SoC with nvSRAM CIM (TCAS 2024) already has event-driven wake-up, inference skipping,
  power gating and a RISC-V host.
- Dong et al. has power switches and CIM wake-up.

So the AP mechanisms are not new, which is consistent with the standing rule not to claim power gating.

## 6. Biases and threats to this appraisal

| Threat | Effect | Mitigation |
|---|---|---|
| Property selection built around HopCIM (confirmation bias) | HopCIM looks unique by construction | Added OCT, Open, Si, En, FAR, where HopCIM is weak; section 4 reports HopCIM's N/P codes |
| Abstract-only evidence (46/60) | "?" columns look like gaps | "?" is never counted as absence; Val is labelled unassessable; Ex is labelled partly a reporting gap |
| Search coverage | Missing papers can create false gaps | Confirmed: the search returned only 5 of 8 known in-scope papers (iMCU, Fu and Li missed; sections 1a, 1b). Semantic Scholar failed on 5/7 queries (HTTP 429); IEEE Xplore was not searched; most chip papers are IEEE |
| Single, unblinded coder | Codes may lean toward HopCIM | Every code has a note in the CSV and can be audited; a second coder is needed for a paper |
| Year window 2024–2026 | Older strong baselines are outside the window, and can empty a column | Confirmed for the front-end-on-CIM column (Jia 2022). DIANA 2022/2023, Garofalo 2022, Shan 2020 and others are covered in `docs/LITERATURE_REVIEW.md`, not here |
| Same paper in two venues (1.73 nJ ISSCC 2024 / JSSC 2025) | Double-counts one design | Both kept as records; count them as one study when quoting numbers |

## 7. What would settle the open cells

In order of value:

1. ~~EPIC, OCT-KWS chip and Cap-ROM SoC, full texts.~~ Done on 2026-12-17 (section 1b).
2. **9.7 µW streaming KWS chip (2026) and charge-pump retrainless chip (ASICON 2025).** Model provenance, front-end, live
   input.
3. **iMCU, again:** is there any accuracy or equality statement for ResNetv1?
4. **IEEE Xplore search, run by the student** (institutional access), with the same queries A1–A4 and B1–B3.
   Also rerun Semantic Scholar with an API key.
5. **A second coder** on the 31 core papers, with Cohen's κ per column.

Until 2–4 are done, use only the claims below.

**Safe to say:**

- No paper found states a model run unchanged and bit-exact to a published reference. Fu et al. states exactness
  to its own model, so say "to a published reference".
- No paper found computes the standard MFCC exactly on a CIM and feeds an unchanged network. Do not say "front-end
  on CIM" alone: Jia 2022 and FFT-on-CIM work exist.
- Few papers report live-microphone or false-alarm results.

**Not safe yet:**

- "first digital SRAM CIM for KWS"
- "first CPU-free CIM KWS"
- "first published model on digital CIM" (iMCU; **EPIC runs all four original MLPerf Tiny models**)
- "digital SRAM CIM for KWS is open" (closed by EPIC and Li et al.)
- anything about cost-model validation in other papers

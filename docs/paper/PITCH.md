# Paper pitch: HopCIM at ICCAD 2027

**Working title:** *Exact by Construction: Model-Preserving Deployment and Cycle-Exact Co-Design for Always-On
Digital Compute-in-Memory*. Suggested change: *Predicted, Then Built: Cycle-Exact and Model-Preserving Deployment on Digital
Compute-in-Memory*, because "by construction" invites the objection "then why is it a result?".
**Target:** ICCAD 2027 (deadline expected mid-April 2027; 6 pages + 1 page of references, double-blind). Alternative:
ASP-DAC 2028 (about July 2027).

**What kind of paper.** A design-methodology paper, not a better-chip paper. It claims no record in power, speed or accuracy.

**Problem.** A designer who puts a published network on a compute-in-memory (CIM) accelerator normally learns two things late, after
the hardware exists: how many cycles each layer takes, and whether the chip still gives the published model's answers. Cost models
are usually approximate, and networks are often retrained, binarised or altered to fit the hardware (HTVM changes the first filter of
MLPerf Tiny's DS-CNN to run it on DIANA).

**Idea.** Fix both from the model file, before the hardware is built. A flow reads a TensorFlow Lite int8 file, writes the hardware
program, predicts the cycles of every layer, and proves that the arithmetic fits. The predictions are committed first. The RTL and the
FPGA board then have to match them.

Labels: [M] measured in RTL or on the FPGA board; [E] energy-model estimate.

## Claim 1 (lead): the timing is fixed first, and the hardware is proved to keep it

**Why this is strong**
- **It holds for every layer, not for a few networks.** There are two sequencers, one that runs programs and one built for keyword spotting. For everything that either can run, and for any data, the RTL is proved to take exactly the cycles of a short formula.
- **It fits in one line, and that line is proved.** For all 1,557,380 legal convolution and dense layers, cycles = (n − 1) × max(9, w) + w + 37, plus 9 for a run's first layer (n passes, w input words in the first pass).
  Residual additions, pooling and ResNet8's final layer add one constant each. The proof runs from the compiler's number to the RTL's busy signal with no step on paper (`docs/FORMAL_COUNT_RESULTS.md`,
  `docs/FORMAL_NET2_RESULTS.md`).
- **It covers all five published networks, 43 operations:** CNN-S, DNN-S and three complete MLPerf Tiny networks: keyword spotting, anomaly detection, and ResNet8 with its residual connections.
- **It gives a guarantee for real time.** For keyword spotting, the audio can change the time of a decision in one place only, and the longest decision is known exactly: 72,505 cycles, 89 % of a 20-ms hop at 4.096 MHz (the front-end's
  own work comes on top; `docs/FORMAL_SEQ_RESULTS.md`).
- **The timing came first.** A new hardware mode was built to it and matched at the first attempt, in RTL and on the board.
- **Found in no earlier work, to our knowledge:** exact cycles proved for a whole class of accelerator layers.

**Main evidence [M].** ARM's CNN-S needed a convolution mode the hardware did not have. The flow predicted 46,002 cycles before that mode's
RTL was written. The first RTL took 46,002, equal in all five layers, and all 100 board runs took the prediction plus a constant fixed
beforehand. Its first layer is limited by fetching inputs, not by the CIM engine, which no earlier network had tested.

**A simple estimate is not enough.** Passes × 9 cycles, the obvious rule, against the same RTL:

| Network | RTL cycles | Our prediction, made before the run | Passes × 9, total | Passes × 9, worst layer |
|---|---:|---:|---:|---:|
| **ARM CNN-S** (new hardware mode) | 46,002 | **0** | **−38 %** | −78 % |
| ARM DNN-S (model file new to the flow) | 990 | **0** | −16 % | −57 % |
| MLPerf Tiny anomaly detection | 2,756 | **0** | −13 % | −67 % |
| MLPerf Tiny ResNet8 | 155,814 | −3 cycles* | −0.2 % | −79 % |
| MLPerf Tiny DS-CNN (keyword spotting) | 67,789 | **0** | −0.4 % | −90 % |

\* In total. Single operations were off by up to 10 cycles and partly cancel. The formulas now proved give all 14 operations exactly, but three of their constants (additions, pooling, final layer) were read from the
finished RTL, so this row keeps the original prediction.

**Not only on five networks [M, RTL simulation].** The rule was then run, with its gate frozen first, on every layer shape that the sequencer's dense and general
convolution modes accept: 957 convolution shapes, 6,032 dense shapes and 400 random programs. All 26,450 cycle counts equal the prediction. Five of six deliberately
broken RTL versions were caught. The sixth, one idle cycle after a dense vector, cannot change any cycle count, so that gate is reported as failed
(`docs/SWEEP_RESULTS.md`).

**Proved, not only tested.** A machine-checked proof shows that the sequencer's RTL keeps its timing contract in every cycle, for every legal program in all of its modes and for all data. It also
finds the broken version that the test missed (`docs/FORMAL_RESULTS.md`). The technique is standard: latency bounds were proved on Verilog in 2012. We found no such proof of exact cycles for an
accelerator, and OSDI 2024 names it as future work. A second proof adds the totals: the one-line formula is exactly what the RTL takes, for each legal layer. Both proofs
hold with two solvers at the board's size of 128 tiles. A third proof covers the keyword-spotting sequencer, for every audio input and every run setting, with three solvers and a second, independent method. All 24 deliberately wrong formulas, timings or
circuits are caught. **Several of them leave every cycle total correct,** one also every output: only the check of every cycle sees them.

For the two large networks the simple rule already gives a good total, so the claim is about every layer, small networks and fetch-limited
layers, not about the DS-CNN's total. Our formula explains why: with 8 words per pass it becomes passes × 9 + 36. Above 9 words the fetch sets the pace and the simple rule fails, by 78 % on CNN-S's
first layer.

**What it was used for.** Three ways to run the depthwise layers were priced before any RTL. The chosen digital unit cut modelled power by
37 % [E] at one decision per 320 ms, and its RTL matched the predicted cycles.

## Claim 2: the published model's outputs, kept exactly, and why that matters

- **Equal outputs [M].** Ten published models equal TensorFlow Lite's reference arithmetic in the integer model, eight of them also on 87,948 real
  inputs with no difference. Five run bit-exact in RTL and, from one
  bitstream, on the board (anomaly detection in three parts, because it does not fit in one).
- **Exactness is not a formality.** Dropping TensorFlow Lite's rounding, which looks harmless, changes **2.4 to 17 % of decisions** on all eight models
  tested and lowers the anomaly-detection AUC by about 0.06. TensorFlow's own two runtimes even differ in a few outputs of that model.
- **What the hardware needs.** An accumulator one bit narrower than the proved width changed no output on these inputs; a 16-bit instead of a 32-bit
  scale multiplier changed up to 1 % of decisions.

## Claim 3: a complete device on an FPGA [M]

- A RISC-V microcontroller (X-HEEP) with the standard MFCC computed exactly on the CIM, a live microphone, and 264 CPU cycles per decision.
- 1,108× (DS-CNN) and 1,459× (ResNet8) fewer network cycles than TensorFlow Lite Micro's reference kernels on the same core and board; 706× fewer than our
  own faster C code for the DS-CNN.

## Closest work

- **HANNAH (DSD 2022), the closest result.** A formula per layer for UltraTrail, a keyword-spotting accelerator, has "no deviation" from RTL simulation on six networks. A later paper on the same
  accelerator (TECS 2025) is 3 cycles off in 22,481. The formula is from the UltraTrail paper (TCAD 2020), which does not say whether it came before the RTL, gives no measured count beside it, and has no
  proof. That design never stalls, so its formula is short; ours has to cover three parts that can each set the pace.
- **Performance interfaces for accelerators (EPFL, HotOS 2023 and OSDI 2024), the closest idea.** They describe an accelerator's timing in a small model, written by reading finished RTL, with
  1.7 % average error on five accelerators. They suggest writing it before the RTL but do not try it. We did: one input write per cycle and five latencies, fixed first, zero error so far.
- **Groq's processor (ISCA 2020)** states exact latency for every layer of a network, because the chip is deterministic. But the chip already exists, and the paper shows no comparison.
- **TPCS (2026)** is cycle-exact before RTL, because its RTL is generated from the model. Ours is not generated from the model.
- **Aladdin (ISCA 2014)** predicts cycles before RTL within 0.9 % on average. Analytical models of deep-learning accelerators are usually further off: 94.3 % average accuracy in Mei et al. (DATE 2022).
- **EPIC (ESSERC 2025)** runs all four original MLPerf Tiny models on a digital CIM chip, without reporting accuracy, an output check or a cycle prediction. So "published networks on
  digital CIM" is not new.
- So "exact cycles", "prediction before RTL" and "proving latency on RTL" are each known. New, to our knowledge: the timing is fixed first, and the RTL is proved to take exactly that many cycles for every legal layer.
  (EPIC, Aladdin, Groq, TPCS and the EPFL papers read in full; IEEE Xplore not searched yet.)

## Weak points

1. **No silicon and no synthesised power or area.** Energy is a model. In that model, CIM and an equally optimised conventional MAC engine are about level,
   and measured keyword chips use far less power (Shan et al., 0.51 µW, with a binarised network).
2. **One author wrote the cycle rule and the RTL,** and the RTL follows the rule's timing contract. The evidence does not show that the rule predicts hardware
   designed by someone else.
3. **No new circuit or architecture.** The contribution is the method and its evidence.

**What we will not claim:** lower power or higher speed than any chip; that exactness improves accuracy (one model gains 3 points without the
rounding); anything about analog CIM; "first CIM keyword spotter"; FFT on CIM; the depthwise split (Garofalo et al.; DIANA); accuracy for
CNN-S or DNN-S (their audio features are inferred).

## Before submission

1. **Synthesis with TSRI libraries** for real area and power (weak point 1).
2. **The same sequencer built by someone else** in the group, from a written note alone (weak point 2; note, test kit and draft gate are ready). None of the closest papers has
   such a test.
3. **IEEE Xplore search.** The seven closest papers found so far are read in full (`docs/gap/rq2_prior_art/`).
4. Spoken-word run on the board at one decision per 320 ms; re-freeze the evidence.

## Questions for you

- Can we get TSRI libraries with Design Compiler and PrimeTime? This decides how strong the paper can be.
- Is ICCAD the right first target for a methodology paper?
- Who in the group could build the sequencer from the note (SystemVerilog, has not seen our RTL), and how would we credit them?
- Authorship, and any group work we must position against.

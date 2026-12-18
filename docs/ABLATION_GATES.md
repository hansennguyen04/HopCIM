# Ablations: is exactness automatic? Gates and analysis plan

**Frozen 2026-12-18, approved by the student, before any ablation was scored**: no ablation script existed. This file is frozen (SHA-256 in
`ABLATION_GATES.sha256`) and never edited; errata go to `ABLATION_RESULTS.md`. Analysis only: no RTL, no bench, no board.

**Question.** A reviewer can say that HopCIM's two results are true by construction: integer arithmetic copied from TensorFlow Lite is exact,
and a sequencer without caches or DRAM has a computable cycle count. These ablations test that objection. Starting from the exact flow,
they remove one ingredient at a time and measure what breaks, on the published networks and inputs already used in RTL.

- **Part A, cycles.** Simplified cycle rules, each missing one term of the pass loop, against the RTL's measured cycles of every layer.
- **Part B, outputs.** Common deployment shortcuts in the integer arithmetic, against TensorFlow Lite Micro's outputs and decisions.

Either outcome is reported. If simplified rules and shortcuts are harmless, the paper says so; if they are not, it says by how much.

## 0. Already known before this gate (disclosed so they are not counted as findings of it)

- **CNN-S, engine only** (computed 2026-12-18, while planning this gate): passes × 9 + each layer's remaining cycles gives 28,642 cycles
  instead of 46,002 (−38 %), and 5,086 instead of 22,446 for layer c0 (−77 %). Variant A1 below is defined inside the pass loop and may
  differ from this by a few cycles; A1's own number is the result.
- **Anomaly detection, single-precision scales:** desktop TFLite differs from TFLite Micro in 222 of 81,272,576 values (2026-12-17,
  `research_discovery/20261217_toycar/`). Decisions were not scored.
- **Approximate keyword spotting** (2026-11-27, `research_discovery/20261127_approx_kws/`): on the MLPerf DS-CNN only, a power-of-two
  requantisation with its residual folded forward cost −0.04 pp, and −26.9 pp without folding. Not repeated here.

## 1. Part A: simplified cycle rules

**Networks and measured cycles** (RTL, every layer, already committed): MLPerf DS-CNN on `cim_seq` (`model/dwu_rtl.json`); ResNet8
(`NET2_RESULTS.md`, N2 table), anomaly detection (`AD_RESULTS.md`), ARM DNN-S (`NET4_RESULTS.md`) and ARM CNN-S (`NET5_RESULTS.md`) on
`cim_gseq`. ARM DS-CNN-S has the MLPerf DS-CNN's shapes and the same counts, so it is not repeated.

**Rules.** T0 is the full rule: `net5` for `cim_gseq` (`hopcim_flow.py`, pass loop `ad_sched.gseq_cycles`), and the S+DWU rule for `cim_seq`.
Each variant changes one thing; everything not named stays as in T0. Layers outside the pass loop (ADD, pooling) keep T0's formula in every
variant.

| | Variant | Change | Applies to |
|---|---|---|---|
| T0 | Full rule | none | all |
| A1 | No gather wait | every row tile gathers 0 words: a pass waits only for the engine | `cim_gseq` |
| A2 | No engine spacing | the minimum of D = 9 cycles between passes is removed; the gather still paces | `cim_gseq` |
| A3 | No bank release | the gather never waits for a bank to be released (`REL` removed) | `cim_gseq` |
| A4 | No requantisation drain | the end of a chain costs nothing (`DONE`, results/`RQ_PER`, `RQ_LAT`, `WB` set to 0) | `cim_gseq` |
| A5 | No fixed latencies | `GAT`, `DONE`, `RQ_LAT`, `WB`, `BAR`, +1 per layer, +9 per run set to 0; for `cim_seq`, the per-layer overheads set to 0 | all |
| B1 | Passes × D | each CIM layer = passes × 9; each depthwise layer on the unit = groups × positions × 9 | all |
| B2 | Peak MAC rate | each layer = its MACs ÷ the engine's peak (a CIM tile: 64 × 16 MACs per 9 cycles; the depthwise unit: its lanes per cycle) | all |

**Metrics.** For every network, variant and layer: cycles, and signed error against the RTL in cycles and in %. Per network: the total's
error, and the largest layer error. T0's own error is reported beside them (ResNet8's add and fully connected layers are priced by allowances,
so T0 is not exact there). A term is **needed** for a network if removing it changes at least one layer's count against T0.

## 2. Part B: arithmetic shortcuts

**Models and inputs** (no accuracy is claimed where the features are inferred):

| Model | Inputs | Decision | Accuracy reported |
|---|---|---|---|
| MLPerf DS-CNN; ARM DS-CNN-S, M, L | 4,890 GSC test clips through HopCIM's integer MFCC (the RTL runs' inputs; `make_inputs(real="kws")`) | top-1 class | yes, labels; unverified |
| MLPerf ResNet8 | 10,000 CIFAR-10 test images | top-1 class | yes, labels; unverified |
| MLPerf anomaly detection | 248 official ToyCar recordings, 48,608 windows (`research_discovery/20261217_toycar/`) | per recording: anomalous or not at the reference's Youden threshold, fixed from the reference before any shortcut is scored | AUC; unverified |
| ARM DNN-S, CNN-S | their 4,890 real inputs (`net4_reference`, `net5_reference`) | top-1 class | no (inferred features) |

Person detection and the streaming wake word are left out: the repository has no real inputs for them.

**Reference.** The exact integer model (`hopcim_flow.forward`). Gate V1 first shows that it equals TFLite on every input of this study.

**Shortcuts** (fixed now; none is added or dropped after scoring starts):

| | Shortcut | Change to the exact arithmetic | Models |
|---|---|---|---|
| S1 | Single-precision scales | each layer's effective scale (input × weight / output) computed in float32, then quantised as usual | all |
| S2 | One-step rounding | requantisation as round-half-away(acc × real scale) in float64, without the fixed-point multiplier | all |
| S3 | No second rounding | the fixed-point multiply kept; its final rounding right shift replaced by an arithmetic (floor) shift | all |
| S4 | Truncation | both steps floor: no rounding anywhere in requantisation | all |
| S5 | 16-bit multiplier | each requantisation multiplier rounded to 16 significant bits | all |
| S6 | Accumulator 1 bit short | every layer's accumulator one bit narrower than its proved reachable width (`bounds()`), wrapping | all |
| S6b | Accumulator 2 bits short | as S6, two bits | all |
| S7 | Pooling by floor | average pooling divides with floor instead of TFLite's rounding | models with average pooling |
| S8 | Residual add in float | ADD computed as round(s1(a − z1) + s2(b − z2)) / so in float64 instead of the 20-bit integer path | ResNet8 |
| S9 | Inexact compute (σ = 0.1, 0.3, 1 %) | Gaussian noise on every accumulator before requantisation, σ a fraction of the layer's proved \|acc\| maximum, rounded to an integer; seeds 1, 2, 3 | all |

**Metrics**, for every shortcut and model, against the reference:
- **m1:** output values changed (int8 values before softmax, over all inputs);
- **m2:** decisions changed, as a count and a rate with a Wilson 95 % interval;
- **m3:** accuracy change in percentage points (exact McNemar p, descriptive only), or the AUC change with a bootstrap 95 % interval
  (2,000 resamples over recordings, seed 1);
- **m4** (S6, S6b): accumulators that wrapped.

**Classes:** *equal* (no value changes); *silent* (values change, no decision does); *decision-changing* (at least one decision);
*accuracy-changing* (|Δ accuracy| ≥ 0.1 pp, or |Δ AUC| ≥ 0.005). With 8 models and 13 conditions, no significance is claimed for any single
cell; effect sizes and intervals are reported.

## 3. Validity gates (the study is void if one fails; a failure is reported, not hidden)

| Gate | Check |
|---|---|
| V1 reference | The exact integer model equals TFLite on every input of Part B: the reference kernels for seven models, TFLite Micro for anomaly detection. On a mismatch: stop and report |
| V2 rule | T0 reproduces every frozen prediction: `hopcim_flow.py --self-check`, `ad_sched.py`'s self-check, and 46,002 (CNN-S), 990 (DNN-S), 2,756 (anomaly detection), 67,789 (DS-CNN) |
| V3 the shortcuts can fail | Before any real input is scored: each shortcut changes at least one value on 1,000 random int8 inputs of at least one model it applies to, and an identity shortcut changes none |
| V4 nothing dropped | Every cell of Parts A and B is reported, the *equal* ones included |
| V5 no redefinition | No shortcut, variant, metric or threshold changes after the first real input is scored. If one must, both results are reported as an erratum |

## 4. Predictions [P]

Written down so they can be wrong. **No claim depends on them being right.**

| | Prediction |
|---|---|
| P1 | A1 (no gather wait) changes only CNN-S among the four `cim_gseq` networks, and only its layer c0 |
| P2 | B2 (peak MAC rate) underestimates every network's total by at least 10 % |
| P3 | S4 (truncation) is decision-changing on at least 6 of the 8 models |
| P4 | S6 (one bit short) changes no output value on at least 6 of the 8 models: real inputs stay far from the proved extremes |
| P5 | S1 (single-precision scales) is *equal* or *silent* on at least 7 of the 8 models |
| P6 | S9 at σ = 1 % is decision-changing on all 8 models |

## 5. What may be claimed, by outcome

- **A term is needed:** "On these networks, a cycle rule without term X is wrong by up to Y % (layer L of network N)." **A term never
  matters:** "Term X never decided a count in these networks." Both are reported.
- **A shortcut is decision-changing:** "Shortcut S changes N of M decisions (rate, 95 % interval) on model K relative to TensorFlow Lite Micro."
- **No shortcut is decision-changing:** "None of these shortcuts changes a decision on these inputs. The value of exactness is then that
  equality can be checked mechanically and that published accuracy carries over unchanged."
- **Never claimed:** results for other models or inputs; that exactness improves accuracy (a shortcut can raise accuracy by chance); anything
  about other tools' timing models (none is run here; see `gap/rq2_prior_art/`); energy or area saved by a shortcut (not measured).

## 6. Not in this study

- The hardware cost of exactness: it needs synthesis of each shortcut's hardware (TSRI or an open flow; later).
- HTVM's first-filter change: it needs retraining.
- Power-of-two requantisation: done on 2026-11-27 (section 0).

## 7. Caveats, always stated with the results

- One author wrote the rules, the RTL and this study.
- Part A tests which terms the rule needs on networks whose RTL counts are already known. It is an ablation, not a prediction.
- The inputs were fixed by earlier studies, not chosen for this one.
- ToyCar recordings are CC BY-NC-SA 4.0: only aggregate numbers are committed, never vectors derived from them.

## 8. Files, order of work, time box

**Files:**
- `model/ablate_timing.py`, `model/ablate_exact.py`;
- logs `sim/logs/ablation_timing.log`, `sim/logs/ablation_exact.log`;
- `model/flow_results/ablation_timing.json`, `ablation_exact.json`;
- results in `docs/ABLATION_RESULTS.md`.

**Order of work:**
1. The student approves; this file is frozen and committed.
2. V2, then Part A (about 1 day).
3. The shortcuts and V3 on random inputs (about 2 days).
4. V1 on the real inputs.
5. Part B on the real inputs (1 to 2 days of computing).
6. Results file, then the student's approval to commit.

**Time box: 2027-01-15.** If it is not done by then, what exists is reported and writing does not wait for it.

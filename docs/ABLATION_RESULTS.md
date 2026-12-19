# Ablations: results against the frozen gate

Gate: [`ABLATION_GATES.md`](ABLATION_GATES.md), frozen at commit `837b835` before any ablation script existed, SHA-256 in
`ABLATION_GATES.sha256` (checked by the scripts at start), unchanged.

**Status, 2026-12-18: Part A done. Part B: V3 and V1 pass; scored as frozen, and again for
ARM's three DS-CNNs with the erratum's inputs. Both are reported.**

## Part A: simplified cycle rules

Script `model/ablate_timing.py`; log `sim/logs/ablation_timing.log`; numbers `model/flow_results/ablation_timing.json`.

**V2 passes.** The full rule (T0) reproduces every frozen prediction: `hopcim_flow.py`'s self-check, `ad_sched.py`'s self-check, and
67,789 (DS-CNN), 2,756 (anomaly detection), 990 (DNN-S) and 46,002 (CNN-S). The script's switchable pass loop equals `ad_sched.gseq_cycles`
on every layer of the four `cim_gseq` networks.

### Totals, error against the RTL

Error of the total, then the worst layer. A dash: the variant does not apply to `cim_seq`.

| Variant | DS-CNN (`cim_seq`) | ResNet8 | Anomaly detection | DNN-S | CNN-S |
|---|---|---|---|---|---|
| T0 full rule | 0 (every layer 0) | +9, +0.006 % (adds +2, FC +3; allowances) | 0 (every layer) | 0 (every layer) | 0 (every layer) |
| A1 no gather wait | – | −0.04 % (FC −12 %) | −2.6 % (d4 −15 %) | −3.2 % (d3 −13 %) | **−37.8 % (c0 −77 %)** |
| A2 no engine spacing | – | **−19.5 % (c1 −30 %)** | −9.3 % (d9 −10 %) | −9.0 % (d0 −9.5 %) | −5.6 % (c1 −11 %) |
| A3 no bank release | – | 0, no layer changed | 0, no layer changed | 0, no layer changed | 0, no layer changed |
| A4 no requantisation drain | – | −0.2 % (FC −64 %) | −10.9 % (d4 −56 %) | −12.1 % (d3 −48 %) | −0.3 % (d4 −56 %) |
| A5 no fixed latencies | −0.4 % (FC −90 %) | −0.2 % (FC −62 %) | −10.8 % (d4 −54 %) | −12.6 % (d3 −46 %) | −0.3 % (d4 −54 %) |
| B1 passes × D | −0.4 % (FC −90 %) | −0.2 % (FC −79 %) | −13.1 % (d4 −67 %) | −15.5 % (d3 −57 %) | **−38.1 % (c0 −78 %)** |
| B2 peak MAC rate | −8.6 % (FC −92 %) | −19.9 % (FC −86 %) | −15.7 % (d5 −91 %) | −29.4 % (d3 −75 %) | −52.3 % (c0 −88 %) |

Every layer of every variant is in the log.

### What it shows

- **For the two large, engine-paced networks, a simple rule is close.** Passes × 9 is within 0.4 % of the RTL in total on DS-CNN and on
  ResNet8, though not per layer (their fully connected layers are off by up to 90 %). For them, exact totals are not hard; exact layers are.
- **The full rule matters for small networks and for the gather-paced layer.** Passes × 9 is wrong by 13 % on anomaly detection, 16 % on
  DNN-S and 38 % on CNN-S. Fixed latencies alone are 11 to 13 % of the small networks' cycles. Without the gather wait, CNN-S's c0 is
  predicted at 5,077 cycles instead of 22,446.
- **Needed terms.** Every term except the bank release changes at least one layer of every `cim_gseq` network. The engine spacing matters most
  for ResNet8 (−19.5 %), the gather for CNN-S, the latencies and the requantisation drain for the small networks.
- **One term never decided a count:** the bank-release wait (A3) changed no layer in any network.
- **A peak-MAC-rate estimate underestimates every network,** by 8.6 % (DS-CNN) to 52 % (CNN-S).

### Predictions (gate section 4)

| | Prediction | Outcome |
|---|---|---|
| P1 | A1 changes only CNN-S, only c0 | **Not as predicted.** A1 changes every pass-loop layer of every `cim_gseq` network, by 1 to 9 cycles: the first gather of a layer is never hidden. It decides the pace only in CNN-S's c0 (−17,369 cycles) |
| P2 | B2 underestimates every total by at least 10 % | **Not as predicted.** DS-CNN −8.6 %; the others −15.7 % to −52.3 % |

### Disclosed beforehand (gate section 0)

The engine-only estimate for CNN-S computed while planning (28,642; c0 5,086) differs from A1 (28,607; c0 5,077) by 35 cycles. A1 also
removes the first gather of every layer.

## Part B: arithmetic shortcuts

Script `model/ablate_exact.py`. The exact model is the flow's arithmetic (`hopcim_flow`), batched over inputs.

### V3 passes (`sim/logs/ablation_v3.log`, `model/flow_results/ablation_v3.json`)

On 1,000 random int8 inputs per model (seed 1):
- with the identity shortcut, the batched model equals `hopcim_flow.forward` on every model (every input; every tenth for ResNet8);
- every shortcut changes at least one output value on at least one model it applies to.

Some shortcuts change nothing on some models even on random inputs:
- S6 (accumulator one bit short) on ResNet8, anomaly detection, DNN-S and CNN-S;
- S6b on anomaly detection;
- S1 on DNN-S.

### V1 passes (`sim/logs/ablation_v1.log`, `model/flow_results/ablation_v1.json`)

The exact model gives the same output before softmax as TensorFlow Lite on every real input of the study, 0 different on all 87,948:

| Model | Reference | Real inputs | Different outputs |
|---|---|---|---|
| MLPerf DS-CNN; ARM DS-CNN-S, M, L | TFLite reference kernels | 4,890 each | 0 |
| ResNet8 | TFLite reference kernels | 10,000 | 0 |
| Anomaly detection | TFLite Micro | 48,608 windows | 0 |
| DNN-S, CNN-S | TFLite reference kernels | 4,890 each | 0 |

The first V1 run stopped with an error before it reported any comparison: the Python environment had no TensorFlow Lite Micro
(`sim/logs/ablation_v1_crashed.log`). The import path was added, as in `model/ad_reference.py`, and results are now printed as each model
finishes. The comparison itself was not changed, and the whole check was run again.

### Erratum: the gate feeds ARM's three DS-CNNs at the wrong input scale

**Written on 2026-12-18 after the frozen scoring and before any corrected shortcut was scored.**

**What is wrong.** Gate section 2 gives ARM DS-CNN-S, M and L "the RTL runs' inputs": HopCIM's integer MFCC, quantised for MLPerf's DS-CNN
(scale 0.585, zero point 83). ARM's models expect scale 1.084 to 1.102 and zero point 96 to 100, so they read each feature at about 1.9 times its
value. The arithmetic is not affected: V1 holds on these inputs. But the models work far from their trained range, so their accuracy and their rate
of changed decisions say little about normal use. The scored accuracy of the exact reference showed it: 30.22 %, 16.87 % and 36.48 %.

**How the cause was found** (exact model only, no shortcut): the label order is right, and the same MFCC values at each model's own scale
give 84.58 % (S), 85.24 % (M) and 85.64 % (L; this last check finished after the rule below was written).

**Correction, the only change:** x' = clip(round((x - 83) x 0.58470291 / s) + z), with s and z the model's own input scale and zero point. MFCC,
clips, labels, models, shortcuts, seeds, metrics, classes and thresholds stay as frozen. V1 is run again on these inputs first; on a mismatch the
erratum stops. The inferred ARM MFCC gives a higher reference accuracy (88.12 % S, 88.73 % M, 89.22 % L) and is **not** used: it would change a second thing.

**Status of the two results.** The frozen results below stay as the gate's result. The corrected ones are a deviation decided after seeing the frozen
results: exploratory, reported beside them (V5), and P3 to P6 are judged on the frozen results, with the corrected outcome stated next to each.

### Results as frozen (`sim/logs/ablation_exact.log`, `model/flow_results/ablation_exact.json`)

Decisions changed against the exact model (= TensorFlow Lite), with the rate, then the accuracy or AUC change. "Equal": no output value changes;
"silent": values change, no decision does. **Bold:** accuracy-changing by the gate's threshold (at least 0.1 pp, or 0.005 AUC). A dash: does not apply.
S9 gives the range over seeds 1 to 3 (bold when every seed passes the threshold). Wilson intervals, McNemar p and every seed are in the log.
Scored with `model/ablate_exact.py` SHA-256 `46d8206566d31096…`; the erratum later added its own command to the script and left this path unchanged.

† ARM DS-CNN-S, M, L: inputs at the wrong scale, see the erratum. Read these three columns only with the corrected ones.

| Shortcut | DS-CNN | ResNet8 | Anomaly det. | DNN-S | CNN-S | ARM DS-CNN-S † | ARM DS-CNN-M † | ARM DS-CNN-L † |
|---|---|---|---|---|---|---|---|---|
| S1 single-precision scales | silent | 1 (0.01 %); −0.01 pp | silent | equal | equal | 1 (0.02 %); +0.00 pp | 1 (0.02 %); +0.00 pp | silent |
| S2 one-step rounding | 24 (0.49 %); −0.02 pp | **203 (2.03 %); −0.10 pp** | 4 (1.61 %); AUC −0.003 | 46 (0.94 %) | 40 (0.82 %) | 172 (3.52 %); +0.04 pp | 65 (1.33 %); −0.04 pp | **144 (2.94 %); −0.12 pp** |
| S3 no second rounding | **119 (2.43 %); −0.49 pp** | **539 (5.39 %); −0.17 pp** | **37 (14.92 %); AUC −0.057** | 205 (4.19 %) | 356 (7.28 %) | **779 (15.93 %); −0.57 pp** | **305 (6.24 %); +2.04 pp** | **473 (9.67 %); −0.12 pp** |
| S4 truncation | **120 (2.45 %); −0.61 pp** | 555 (5.55 %); −0.04 pp | **42 (16.94 %); AUC −0.060** | 212 (4.34 %) | 353 (7.22 %) | **779 (15.93 %); −0.72 pp** | **325 (6.65 %); +1.88 pp** | **460 (9.41 %); −0.25 pp** |
| S5 16-bit multiplier | 8 (0.16 %); −0.04 pp | **103 (1.03 %); −0.20 pp** | 1 (0.40 %); AUC +0.000 | silent | 1 (0.02 %) | 33 (0.67 %); +0.00 pp | 18 (0.37 %); +0.00 pp | **44 (0.90 %); +0.12 pp** |
| S6 accumulator 1 bit short | equal | equal | equal | equal | equal | equal | equal | equal |
| S6b accumulator 2 bits short | 1 (0.02 %); −0.02 pp | **443 (4.43 %); −1.17 pp** | equal | equal | equal | 3 (0.06 %); −0.04 pp | **305 (6.24 %); +0.76 pp** | **35 (0.72 %); −0.16 pp** |
| S7 pooling by floor | **54 (1.10 %); +0.55 pp** | **406 (4.06 %); −0.23 pp** | – | – | – | 145 (2.97 %); −0.02 pp | **58 (1.19 %); +0.41 pp** | **86 (1.76 %); +0.41 pp** |
| S8 residual add in float | – | equal | – | – | – | – | – | – |
| S9 noise σ = 0.1 % (3 seeds) | **6.9–7.7 %; −4.4 to −3.5 pp** | **13.2–13.3 %; −5.6 to −5.5 pp** | 57.7 %; AUC −0.003 to +0.008 | 31.0–31.9 % | 76.7–77.9 % | **29.6–29.9 %; −1.5 to −1.1 pp** | **17.6–18.2 %; −1.2 to −0.7 pp** | **33.7–34.2 %; −6.5 to −5.1 pp** |
| S9 noise σ = 0.3 % (3 seeds) | **56.5–57.6 %; −52.4 to −51.4 pp** | **58.4–59.1 %; −47.5 to −46.5 pp** | **57.7 %; AUC −0.183 to −0.169** | 72.1–74.3 % | 89.6–90.4 % | **76.5–77.3 %; −13.8 to −13.1 pp** | **36.9–37.7 %; −6.2 to −5.8 pp** | **69.2–69.5 %; −20.2 to −19.4 pp** |
| S9 noise σ = 1 % (3 seeds) | **87.0–87.4 %; −83.0 to −82.7 pp** | **88.5–89.3 %; −76.7 to −75.7 pp** | **57.7 %; AUC −0.222 to −0.199** | 88.7–89.5 % | 91.2–91.8 % | **89.9–90.2 %; −22.1 to −21.0 pp** | **62.0–63.1 %; −8.4 to −7.6 pp** | **90.4–90.7 %; −28.1 to −27.6 pp** |

Reference accuracy (unverified): DS-CNN 91.80 %, ResNet8 87.07 %, anomaly detection AUC 0.862.

### What the frozen results show (the five models with the right inputs)

- **TFLite's rounding is not a detail.** Dropping the second rounding (S3) or all rounding (S4) changes 2.4 to 16.9 % of decisions on every model,
  and lowers the anomaly-detection AUC by about 0.06. Even S2, which rounds the exact real product once instead of twice, changes
  0.5 to 2.0 % of decisions on every model.
- **Single-precision scales (S1) almost never matter here:** they change output values on three of the five models and one decision of 10,000 on ResNet8.
- **The proved accumulator width has one bit to spare on these inputs, and no more in general:** one bit short (S6) changes nothing on any model;
  two bits short (S6b) costs ResNet8 1.17 pp.
- **Doing the residual add in float (S8) changes nothing on ResNet8's 10,000 images.** It did change values on random inputs (V3).
- **A shortcut can raise accuracy by chance:** floor pooling (S7) gains 0.55 pp on DS-CNN and loses 0.23 pp on ResNet8. No claim follows from either.
- **Noise on the accumulators (S9) is the most damaging condition.** At σ = 0.1 %, DS-CNN loses 3.5 to 4.4 pp and ResNet8 5.5 to 5.7 pp.
  - σ is a fraction of the layer's *proved* |accumulator| maximum. Real accumulators never needed the top bit of that range (S6), so
    relative to the real signal the noise is probably larger than the number suggests (not measured). The gate took these levels from no published chip, so S9 says nothing about any analog CIM chip.
  - On anomaly detection every noise level and seed flips the same 143 recordings: noise raises every reconstruction error, so all recordings cross
    the fixed threshold. At σ = 0.1 % the AUC stays within 0.008, so a threshold set again on noisy outputs could recover much of it. That was not tested.

### Predictions P3 to P6, judged on the frozen results

| | Prediction | Outcome |
|---|---|---|
| P3 | S4 decision-changing on at least 6 of 8 models | **As predicted:** 8 of 8 |
| P4 | S6 changes no output value on at least 6 of 8 | **As predicted:** 8 of 8, no accumulator wrapped |
| P5 | S1 equal or silent on at least 7 of 8 | **Not as predicted:** 5 of 8. ResNet8, ARM DS-CNN-S and ARM DS-CNN-M each change exactly one decision |
| P6 | S9 at σ = 1 % decision-changing on all 8 | **As predicted:** 8 of 8, with every seed |

### Corrected results for ARM's three DS-CNNs (the erratum; exploratory)

`model/ablate_exact.py erratum`; log `sim/logs/ablation_exact_own_scale.log`; numbers `model/flow_results/ablation_exact_own_scale.json`.
V1 holds on the corrected inputs: 0 of 4,890 outputs different from TensorFlow Lite on each model. Same notation as above.

| Shortcut | DS-CNN-S | DS-CNN-M | DS-CNN-L |
|---|---|---|---|
| S1 single-precision scales | silent | silent | silent |
| S2 one-step rounding | 122 (2.49 %); −0.02 pp | 125 (2.56 %); +0.00 pp | 71 (1.45 %); +0.02 pp |
| S3 no second rounding | 508 (10.39 %); −0.06 pp | **524 (10.72 %); +3.39 pp** | **444 (9.08 %); +0.45 pp** |
| S4 truncation | 517 (10.57 %); +0.08 pp | **533 (10.90 %); +2.84 pp** | **446 (9.12 %); +0.41 pp** |
| S5 16-bit multiplier | 12 (0.25 %); −0.08 pp | 20 (0.41 %); +0.02 pp | 10 (0.20 %); +0.04 pp |
| S6 accumulator 1 bit short | equal | equal | equal |
| S6b accumulator 2 bits short | silent | silent | 1 (0.02 %); +0.00 pp |
| S7 pooling by floor | 67 (1.37 %); −0.04 pp | 42 (0.86 %); −0.02 pp | **33 (0.67 %); +0.10 pp** |
| S9 noise σ = 0.1 % (3 seeds) | **26.7–27.4 %; −14.8 to −14.3 pp** | **34.0–34.6 %; −22.4 to −21.2 pp** | **32.1–32.9 %; −20.8 to −20.0 pp** |
| S9 noise σ = 0.3 % (3 seeds) | **83.6–84.9 %; −70.3 to −69.3 pp** | **87.0–87.6 %; −73.3 to −72.5 pp** | **85.8–86.9 %; −72.8 to −72.1 pp** |
| S9 noise σ = 1 % (3 seeds) | **90.8–91.2 %; −76.4 to −76.0 pp** | **91.1–91.6 %; −77.0 to −76.2 pp** | **90.9–91.4 %; −77.3 to −76.9 pp** |

Reference accuracy (unverified): 84.58 %, 85.24 % and 85.64 %. ARM reports more (93.11 % for S), with its own front-end and test split.

**What changes with the correction:**
- **S3 and S4 stay decision-changing** on all three, at 9 to 11 % of decisions. S2 changes 1.5 to 2.6 %. S6 still changes nothing.
- **S1 becomes silent on all three.** Over the eight models with the corrected inputs, P5 would hold (7 of 8; ResNet8 changes one decision of 10,000).
  P5 is still counted as not as predicted: it is judged on the frozen results. P3, P4 and P6 come out the same either way.
- **Changed decisions are not lost accuracy.** Without rounding, DS-CNN-M is 2.8 to 3.4 pp *more* accurate on these clips. The MFCC here is not the
  one ARM trained with, and a biased rounding may partly offset that; this was not tested. The gate allows no claim from it (section 5).
- **S9 hurts these models more** than the frozen inputs suggested: −14 to −22 pp at σ = 0.1 %.

### What both parts support

- "Dropping TensorFlow Lite's rounding in requantisation (S3, S4) changes 2.4 to 17 % of decisions on all eight published models, against the exact
  integer result." Rates use the corrected inputs for ARM's DS-CNNs; with the frozen inputs, the upper end is the same 17 % (16.9 %).
- "On these inputs, single-precision scales changed at most one decision per model, and an accumulator one bit narrower than the proved width changed
  no output value."
- Not supported: that exactness improves accuracy (S3, S4 and S7 raise it on some models), or anything about analog CIM chips (S9).

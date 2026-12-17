# The HopCIM flow: a published int8 model in, an exact integer model, proved bounds, a mapping and predictions out

`model/hopcim_flow.py` turns what was done by hand for the MLPerf Tiny DS-CNN and for ResNet8 into one step that takes a
TFLite int8 model file and needs no per-model code. Started 2026-11-26.

```bash
~/venvs/kwsgate/bin/python model/hopcim_flow.py <model.tflite> [--name N] [--random 50] [--real kws|cifar|none] [--real-n 100] [--dw-on-cim]
```

Writes `model/flow_results/<name>.json` (everything) and `<name>.md` (a one-page report).

Labels: [M] measured (RTL, board) · [E] energy-model estimate · [P] prediction for a configuration not built in RTL.

## 1. What it does

| Step | What | How it is shown correct |
|---|---|---|
| 1 Parse | operators with padding, strides, fused activation and depth multiplier; tensors with per-channel quantisation and weights, read from the flatbuffer with TFLite's own schema (`schema_py_generated`) | – |
| 2 Exact integer model | every operator in TFLite's reference arithmetic (gemmlowp `SaturatingRoundingDoublingHighMul`, `RoundingDivideByPOT`, `QuantizeMultiplier`, int8 average-pool rounding, the int8 ADD with a 20-bit left shift) | compared **tensor by tensor** with TFLite's reference kernels (`BUILTIN_REF`) on random, extreme (all −128, all 127) and real inputs |
| 3 Bounds | the largest accumulator any int8 input can reach, per layer: max over channels of (max \|x − z_in\|) · Σ\|w\| + \|bias\|; requantisation multipliers and shifts | checked against TFLite's int32, the CIM engine's 48-bit accumulators, and the depthwise unit's 20-bit accumulators (products without bias) |
| 4 Map | layers onto 64 × 16 int8 tiles (128 slots, 8 for the front-end): R = ⌈rows/64⌉ row tiles × C = ⌈C_out/16⌉ column tiles; depthwise layers on the digital unit (7-channel groups, 9 chunks a vector) or on block-diagonal tiles (S); activation memory in 56-bit words (7 channels) | equal to the RTL's tile and pass counts for both networks built (§3) |
| 5 Predict | cycles with the default design's sequencer rules: a CIM layer takes passes × D + overhead (D = max(8, b) = 9; overhead 33 for the first convolution, 31 for pointwise, 83 for the FC), a depthwise layer on the unit takes groups × positions × 9 + 10; average pooling fused into the last pointwise layer's requantisation. Energy [E] with unit costs (per pass, per activation read and byte written, per requantisation, per sequencer cycle, per unit MAC) and leakage by tiles, macros (16 tiles each) and activation-memory size | rules and costs calibrated on the S+DWU RTL; they reproduce it exactly (§3); every other configuration is a prediction [P] |

## 2. Results on five published models

The three ARM models are from ARM's ML-Zoo (`ARM-software/ML-zoo`, now `Arm-Examples/ML-zoo`), `models/keyword_spotting/ds_cnn_{small,medium,large}/…/tflite_int8/`:
licence **Apache-2.0** (repository and each model's `definition.yaml`); SHA-1 of each file equal to the one ARM publishes;
provenance "Hello Edge" (Zhang et al., arXiv 1711.07128); ARM's reported accuracy on the GSC test set 93.11 / 93.93 / 94.52 %.
Local copies: `~/APlus_Project/ml_zoo_kws/` (not in the repository).

| Model | Operators | Exact against TFLite (inputs) | Accumulator bits (≤ 32 / ≤ 48) | DWU products (≤ 20) | Network tiles (largest layer) | Fits today's hardware | Cycles | Energy / inference [E] | Power at 20 ms / 40 ms / U [E] |
|---|---|---|---:|---:|---:|---|---:|---:|---|
| MLPerf Tiny DS-CNN (`kws_ref_model.tflite`) | conv, DW, pool, FC | **every tensor, 252** (2 extreme, 50 random, 200 GSC clips) | 21 | 19 | 21 (4) | yes | **67,789 [M]** | 1,013.2 nJ | 75.80 / 50.29 / 27.96 µW |
| ARM DS-CNN-S | conv, DW, pool, FC | **every tensor, 152** | 22 | 19 | 21 (4) | yes: same shapes; **run in RTL, below** | **67,789 [M]** | 1,013.2 nJ | 75.80 / 50.29 / 27.96 µW |
| ARM DS-CNN-M (172 channels) | conv (stride 2,1), DW (one stride 2) | **every tensor, 152** | 23 | 20 | 146 (33) | no: 146 + 8 > 128 tiles; activation tensor 6,250 words > 1,250; the unit has no stride-2 mode | 160,777 [P] | 2,351.3 nJ | 196.2 / 137.2 / 85.6 µW |
| ARM DS-CNN-L (276 channels, 5 blocks) | as M | **every tensor, 152** | 23 | 19 | 473 (90) | no: as M, more so | 421,116 [P] | 5,658.2 nJ | 488.1 / 346.5 / 222.6 µW |
| MLPerf Tiny ResNet8 | conv, ADD, pool, FC | **every tensor, 232** (2, 30 random, 200 CIFAR-10) | 24 | – | **86 (36) = RTL** | runs on `cim_gseq` (ADD is not in `cim_seq`) | (`cim_gseq`: §3) | – | – |

Reading the table:
- **Exactness carries to every model**, including two (M, L) with shapes HopCIM never ran: the integer model is
  general, not tuned to the DS-CNN.
- **ARM's DS-CNN-S has the MLPerf DS-CNN's shapes and quantisation structure** (every ReLU output at zero point −128)
  with its own weights, biases, multipliers and zero points (input 100, FC output 57), so the existing hardware runs it as
  it is (§3).
- **M and L show what the flow is for**: they do not fit (tiles, activation memory, a stride-2 depthwise layer), and the
  report says by how much, before any RTL. The DWU's 20-bit accumulators are exactly wide enough for M's depthwise
  products.
- M's and L's powers assume every tile resident (they exceed 128) and are only an illustration of scaling.
- The ARM models expect ARM's MFCC; HopCIM's integer MFCC is MLPerf's front-end. The exactness checks use HopCIM's
  features as inputs, which is valid for exactness, not for accuracy; no accuracy is claimed for the ARM models.

## 3. Validation

### 3.1 Predictions against RTL

| Network | What is compared | Result |
|---|---|---|
| MLPerf DS-CNN on `cim_seq` (S+DWU) | cycles of every layer; passes, activation reads, activation byte writes, requantisations, unit MACs | **all equal** [M]: 67,789 cycles; 2,501 / 42,960 / 64,000 / 72,012 / 288,000 (`model/dwu_rtl.json`) |
| **ARM DS-CNN-S on the unchanged `cim_seq`** (new, 2026-11-26) | every layer of clip 0, logits and class of 20 clips, both synthetic parameter sets; S+DWU and S | **0 errors in both**; S+DWU **67,789** cycles (= the prediction), S 67,841; layer by layer 4,533, +11,260, +4,531, … as predicted [M] |
| ARM DS-CNN-S, all 4,890 GSC test clips (HopCIM features), S+DWU | logits and class of every clip | **4,890 clips, 0 logit or class errors**; 67,789 cycles on every clip [M] |
| ResNet8 on `cim_gseq` | tiles, passes; cycles | tiles 86 and passes 15,617 **equal**; cycles by the hand model `resnet_sched.py`: 155,811 against 155,814 in RTL (**+3, 0.002 %**; the FC is a conservative allowance) — not exact; the flow does not yet model `cim_gseq` itself |

The RTL runs of ARM's model were made in a scratch copy with vectors from `model/gen_seq_vectors.py` on its exported
parameters; the repository's vectors were not changed. The run logs are kept in `sim/logs/armzoo_ds_cnn_s/`.

### 3.2 The cost model against published tools (re-run 2026-11-26, results identical to the committed ones)

| Tool | Comparison | Result |
|---|---|---|
| ZigZag-IMC (commit df34a6f, its own `ds_cnn.onnx`) | `energy_est.py`'s transcribed equations, same settings (8-bit input, full switching) | pointwise **1.000**, FC 1.020; conv1 0.685 and depthwise 0.241 where the tool charges used rows only; at the measured activity **1.029 overall** (`docs/ENERGY_ESTIMATE.md` §11) |
| DeFiNES (HPCA 2023) | activation-memory traffic counted by the schedule model | pointwise reads 1,250 vs 1,250 (**1.000**); depthwise reads 10,500 vs 9,490 valid taps (1.106) or 11,250 padded (0.933); depthwise output writes 1,250 vs 1,143 words (1.094) (`model/streamfuse_defines.json`) |

### 3.3 Exactness against compilers that change the model

| Toolchain | Model on the hardware | Equal to the published model? |
|---|---|---|
| TensorFlow Lite Micro, reference kernels | unchanged | yes (the reference); on HopCIM's CPU 1,000 / 1,000 outputs equal (`MLPERF_TINY.md` §9) |
| HTVM on DIANA (Van Delm et al.) | the DS-CNN with its first filter changed to 7 × 5 (`LITERATURE_REVIEW.md`; MATCH's own run of the same chip is not stated to keep it unchanged either) | no |
| Analog and binary CIM KWS works (Shan, Jia, Fu, Lee, CIMR-V) | retrained, binarised or ternary networks | no |
| **This flow + HopCIM** | unchanged | **yes, every tensor** (§2), and in RTL for three models (§3.1) |

### 3.4 Model-guided design: the depthwise studies

The flow's step 5 is the method that chose the default design:
1. **Price the options before any RTL.** `DWSWAP_STUDY.md`: the depthwise layers swapped onto two working tiles (V),
   feature-stationary (FS) and a digital unit (DIG), each priced with the same model; V passed every gate but G5
   (DIG 27.72 against V's 28.13 µW at U [E]).
2. **Freeze the gates.** `DWU_GATES.md`, committed at `95b8cf8` before the RTL, with the predicted cycles and counters
   (`model/dwu_prediction.json`).
3. **Build and compare.** The RTL equalled the model in every layer and counter (67,789 cycles), 4,890 clips exact, board
   60 / 60 exact (`DWU_RESULTS.md`).

## 4. Limits

- Cycle rules and energy unit costs are calibrated on one built configuration (S+DWU). Shapes it does not contain (row
  tiles R > 1, stride-2 depthwise, other pool sizes) are predictions [P], not validated.
- Energy is the project's model [E] (`ENERGY_ESTIMATE.md`), linearised into unit costs; leakage scales with tiles, macros
  and activation-memory size only.
- Supported operators: CONV_2D, DEPTHWISE_CONV_2D (depth multiplier 1), FULLY_CONNECTED, AVERAGE_POOL_2D, ADD, RESHAPE;
  SOFTMAX is not modelled (exactness is shown up to the logits). No dilation.
- **"Exact" means TFLite Micro for fully connected layers with one weight scale.** The flow forms input scale x weight scale in
  double precision, as TFLite Micro does; desktop TFLite uses single precision. Over all reachable accumulator values this never
  changes an output of MLPerf Tiny's other four models or ARM's DS-CNN S and M. It changes one accumulator value in MLPerf Tiny's
  anomaly detection model (-88337) and one in ARM's DS-CNN L (-171706), each by one output step. Other models need the same check
  (`research_discovery/20261217_toycar/accumulator_values.py`).
- Descriptors: `cim_seq` is fixed-function for the DS-CNN shape; `cim_gseq` descriptors for ResNet8 come from
  `model/gen_net2_vectors.py`. Generating descriptors from the flow's mapping is the next step.

## 5. Reproduce

```bash
cd model
PY=~/venvs/kwsgate/bin/python
$PY hopcim_flow.py ../../kws_gate/mlperf_tiny_kws/trained_models/kws_ref_model.tflite --name mlperf_dscnn --real kws --real-n 200
$PY hopcim_flow.py ../../mlperf_tiny/tiny/benchmark/training/image_classification/trained_models/pretrainedResnet_quant.tflite --name resnet8 --random 30 --real cifar --real-n 200
for m in s m l; do $PY hopcim_flow.py ../../ml_zoo_kws/ds_cnn_$m/ds_cnn_${m}_quantized.tflite --name armzoo_ds_cnn_$m --real kws; done
```

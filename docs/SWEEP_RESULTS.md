# The cycle rule on every layer shape: results against the frozen gate

Gate: [`SWEEP_GATES.md`](SWEEP_GATES.md), frozen at commit `870b07a`, SHA-256 in `SWEEP_GATES.sha256`, unchanged. RTL simulation only. Log: `sim/logs/sweep_gate.log`.

**Status, 2026-12-19: W1, W2 and W3 pass. W4 fails: five of the six broken variants were caught, variant (b) was not.**
No cycle count and no output byte differed from its prediction. W4 failed because the gate asked for something this sweep cannot see (section 2).

## 1. Gates

| | Gate | Result |
|---|---|---|
| W1 | Outputs | **PASS.** 20,520 programs (both data sets), 30,514,208 bytes compared, 0 wrong. No hang, no pass started early, no input row overwritten while read |
| W2 | Cycles, single layers | **PASS.** 9,860 programs × 2 data sets: every count equals its prediction |
| W3 | Cycles, programs of several layers | **PASS.** 3,365 layer ends × 2 data sets: every count equals its prediction |
| W4 | The test can fail | **FAIL.** (a), (c), (d), (e), (f) caught; (b) not caught |

26,450 cycle counts were compared. The longest run is 294,957 cycles. The gather-paced shapes, of which the networks had used one, are exact too
(660 programs). Programs, predictions, rule and RTL are the frozen ones: RTL SHA-256 `f01dc9869e7459ec…` (sequencer), `a03ca16a2e1c76cc…` (engine).

### W4, data set 1

| | Broken variant | Cycle counts changed, of 13,225 | Programs with wrong outputs, of 10,260 | Caught |
|---|---|---:|---:|---|
| a | one idle cycle after every vector, general mode | 1,708 | 0 | yes |
| b | one idle cycle after every vector, dense mode | **0** | 0 | **no** |
| c | a bank is refilled only 12 cycles after its pass started | 7,460 | 0 | yes |
| d | a pass starts one cycle late | 13,225 | 0 | yes |
| e | a layer ends one cycle late | 13,225 | 0 | yes |
| f | taps restart at every row tile | 0 | 3,236 | yes, by the outputs |

## 2. Why (b) was not caught

The engine starts a pass at most every 9 cycles. A dense vector takes at most 8 writes, so one idle cycle after it still fits into the 9 and no pass starts later.
No dense layer of any shape can show this change in its cycle count.

It is a fault of the gate, not of the RTL or the bench. The contract of `SEQ_SPEC.md` §6 gives the same answer, and asking it before the freeze would
have shown that (b) cannot be caught. This was checked after the result:

- The variant does change the RTL. On the 64-value dense shapes the pauses of one cycle between engine writes rise from 325,020 to 335,519; the contract
  gives the same two numbers.
- Two idle cycles instead of one are visible (next section).

**Consequence for the claim.** The cycle counts are exact either way. But in dense mode they do not prove that there is no idle cycle between vectors: with 64-value
vectors they rule out two or more, and shorter vectors hide more than one.

## 3. Exploratory, after the gate

These were not pre-registered and replace no gate. Script `sim/sweep_variant_contract.py`.

**A changed contract predicts changed hardware.** In each variant one number of the contract was changed the way the variant changes the RTL. Variant (g), two idle
cycles after every dense vector, was added because of (b); its 3,128 changed counts were computed before it was run.

| Variant | Number changed in the contract | Counts that move: contract | RTL | Counts where the RTL differs from the changed contract |
|---|---|---:|---:|---:|
| a | idle cycles after a general vector: 0 → 1 | 1,708 | 1,708 | 0 of 13,225 |
| b | idle cycles after a dense vector: 0 → 1 | 0 | 0 | 0 of 13,225 |
| c | bank reuse: 3 → 12 | 7,460 | 7,460 | 0 of 13,225 |
| d | last write to pass start: 1 → 2 | 13,225 | 13,225 | 0 of 13,225 |
| e | last pass to layer end: 32 → 33 | 13,225 | 13,225 | 0 of 13,225 |
| g | idle cycles after a dense vector: 0 → 2 | 3,128 | 3,128 | 0 of 13,225 |

The contract therefore describes not only this RTL but also how its timing moves when one part of it changes. All six variants were made by the rule's author, and the
comparisons for (a) to (e) were computed after W4 had started.

**The simple estimate, passes × 9, on the same 9,860 layers:**

| Layers | Programs | Median error | Worst error | Within 1 % |
|---|---:|---:|---:|---:|
| all | 9,860 | −3.1 % | −91.8 % | 1,380 |
| general convolution | 3,828 | −12.2 % | −91.8 % | 815 |
| dense | 6,032 | −2.2 % | −83.3 % | 565 |
| gather-paced | 660 | −81.6 % | −91.8 % | 0 |

These are shapes, not a workload: small layers count as much as large ones, so the medians say nothing about a typical network (`ABLATION_RESULTS.md` has those).

## 4. What may be said

The gate tied its sentence to W1 to W4 and has no row for a failed W4. W2 and W3, which the sentence is about, passed. The sentence is therefore kept **only together with W4's result:**

> In RTL simulation, one write per cycle and five latencies predict the cycle count of every layer shape the sequencer's dense and general convolution modes
> accept (957 convolution shapes at four map sizes, 6,032 dense shapes) and of 400 random programs, with no error. Five of six deliberately broken versions of the
> RTL were caught; the sixth, one idle cycle after a dense vector, cannot change any cycle count.

**Always said with it:** same author for the rule and the RTL; the number of positions is sampled, not covered; the sequencer's older modes (ResNet8's convolution,
addition, pooling) and the keyword-spotting sequencer are not in the sweep.

**Not claimed:** that the rule predicts hardware built by someone else (`INDEP_GATES.md`); anything about power, accuracy or speed; "first". Section 3 is always called exploratory.

## 5. Disclosures

- The test data were written after the freeze, in 3 min 37 s; the RTL runs took 18 min 5 s.
- The first start of the variant job stopped before building anything, because its wait for the sweep job ended early. It was started again without the wait; no variant ran twice.
- No shape was removed, and neither the rule, the RTL nor the bench was changed. The pauses in section 2 come from a counter in a temporary copy of the bench.
- `SEQ_SPEC.md` was committed with the gate because the gate cites it. It is the draft specification for the independent build.

## 6. Reproduce

```
python3 model/gseq_sweep.py sweep <worlds>                        # test data
sim/run_gseq_x.sh <out> <worlds>/*                                # both data sets on the RTL, outputs checked (W1)
python3 model/gseq_sweep.py check <out>                           # cycles (W2, W3)
python3 sim/run_sweep_mutants.py <worlds> <variants>              # W4
python3 sim/sweep_variant_contract.py <worlds> <variants> build   # section 3, with variant (g)
```

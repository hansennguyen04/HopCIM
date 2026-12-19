# Hardware written by someone else: gates

**Frozen 2026-12-19, approved by the student, before the implementer received anything.** This file is frozen (SHA-256 in `INDEP_GATES.sha256`) and never edited; errata go to `INDEP_RESULTS.md`. The implementer is a labmate of the student who has never seen HopCIM's RTL, repository or cycle counts, can finish by
2027-02-19, and will use an AI assistant (student, 2026-12-19). The sweep this test builds on has been run: every cycle count exact; its gate W4 failed (`SWEEP_RESULTS.md`).

**Question.** One author wrote HopCIM's cycle rule and its RTL. If another person builds the sequencer from a written note alone, does the rule, unchanged,
still predict every cycle?

**What a pass would and would not show.** The note (`SEQ_SPEC.md`) fixes when things happen at the module's ports: one write per cycle and five latencies. Everything
inside is the implementer's choice. A pass shows that these numbers are enough for a second person to build hardware whose cycles are known beforehand. It does
**not** show that the rule predicts hardware designed without that contract.

## 1. Who, and what they get

- **The implementer** knows SystemVerilog and has not seen HopCIM's RTL, its repository, its cycle counts or the paper draft. The student and Claude do not write, edit or
  debug their module.
- **They get a kit** (`sim/make_indep_kit.sh`): the cover sheet, `SEQ_SPEC.md`, the engine's source, an empty module, the bench, and 15 practice programs with expected outputs.
  No predicted count and no name of a network is in it.
- **Size:** HopCIM's own module is 797 lines and has five modes; this one needs two of them.
- **An AI assistant is allowed, with conditions,** because the implementer will use one:
  - **not Claude,** in any product. Claude helped to write HopCIM's RTL, so the same model could arrive at the same design without having seen it, and two such modules would not be independent;
  - from the implementer's own account and computer, never one that has been used for HopCIM;
  - the full conversations are kept and handed over with the module;
  - the implementer writes half a page on how the module works, in their own words.
  If only Claude is available to them, the student decides before the work starts, and every statement about the result says so.
- **Credit** (co-author or acknowledgement) is agreed with the advisor before the work starts.

## 2. Procedure

1. Questions and answers in writing, in one file. Answers may explain the note; they may not show or describe our RTL. Every answer that adds information is listed in the results as a gap in the note.
2. The implementer hands over one file, `gseq_x.sv`, that passes the practice programs.
3. We run the **sealed set** (`sim/score_indep.py`, step `outputs`): ARM CNN-S, ARM DNN-S (20 real inputs each) and MLPerf Tiny's anomaly detection network (20 random inputs), every layer.
4. Wrong outputs are reported back as "set m, program n: k bytes wrong", without any cycle count. They may fix and hand over again; every version is kept and counted.
5. **Cycles are judged once, on the first version whose outputs are all right on the sealed set.** The implementer learns the predicted counts only after that. The script (step `cycles`) refuses before the
   outputs are right, and refuses a second judgement.
6. Then the sweep of `SWEEP_GATES.md` runs on the same version.
7. Reported, not a gate: their module against the contract machine (`formal/contract.sv`) in every cycle. It can differ without changing a count, because T3 lets a bank be refilled between `p + 3` and `p + 8`.
   `formal/` is never part of the kit.

## 3. Gates

| | Gate | Pass |
|---|---|---|
| J1 | Outputs, sealed set | every byte of all 19 layers (5 + 4 + 10), 20 inputs each, right; no pass started early, no input row overwritten while read |
| J2 | Cycles, sealed set | every one of the 19 layers equals the frozen prediction (CNN-S 46,002, DNN-S 990, anomaly detection 2,756 in total) |
| J3 | Every shape | all programs of the sweep: outputs right and cycles equal. (Equal cycles do not prove T2 in dense mode: an idle cycle there can stay hidden, `SWEEP_RESULTS.md` §2) |
| J4 | Independence | the implementer's signed statement and explanation (cover sheet); the question file; the AI conversations, with nothing of HopCIM's RTL in them; a comparison of the two modules' source, showing that it is not a copy |

**Sealed set:** SHA-256 of the list of file hashes `34d33faf4b362891…`; written by `model/gseq_sweep.py nets`. Never given to the implementer.

**The test can fail (checked 2026-12-19 on HopCIM's own module and broken versions of it):**

| Module | J1 | J2 | Writes against the contract (step 7) |
|---|---|---|---|
| HopCIM's own | pass | 19 of 19 layers | 0 cycles differ |
| a pass starts one cycle late | pass | 0 of 19 | differ |
| taps restart at every row tile | fail, so cycles are not judged | | |
| one idle cycle after every dense vector | pass | **19 of 19: not visible in a layer's count** | differ |

The last row is known beforehand: such a module would pass J2 and J3, correctly, because its cycle counts are the predicted ones. Step 7 reports it.

**If a cycle count differs,** the first number is reported as the result, and the cause is put in one of three classes, quoting the sentence of the note:

| Class | Meaning | Effect on the claim |
|---|---|---|
| The note is silent or unclear | our contract is incomplete | counts against the claim; the missing number is added and named |
| The note is clear, the module departs from it | an implementation defect | reported; a corrected version may be scored and is reported second |
| The note cannot be met | our contract is wrong | the claim falls |

## 4. What may be said afterwards

| Result | Allowed |
|---|---|
| J1 to J4 pass | "A second engineer, working with an AI assistant [name] and given only a written contract of one write per cycle and five latencies, built the sequencer without access to ours; the cycle rule, frozen beforehand, predicted every layer of three published networks and every shape of the sweep exactly" |
| J1 and J2 pass, J3 not | the same for the three networks, with the share of shapes that is exact |
| J2 fails | the differences, their class, and what the contract lacked |
| Not finished in time | "not done"; the paper keeps the one-author limitation |

**Always said with it:** one implementer, one module, RTL simulation; the engine was supplied; which AI assistant was used and for what; HopCIM's own RTL was written with a different one (Claude).

**Time box:** hand-over by 2027-02-19, so that the result can reach a mid-April submission. Later versions are reported, but not in that submission.

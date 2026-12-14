# HopCIM-AP: the RTL against its frozen gates

Built 2026-11-27. Gates: [`HOPCIM_AP_GATES.md`](HOPCIM_AP_GATES.md), frozen at commit `77c57bd` before any RTL and
before any held-out data, SHA-256 `b3282c11…4387940d` (`HOPCIM_AP_GATES.sha256`), unchanged. Predictions:
`model/hopcim_ap.py`, `model/ap_prediction.json`, `model/ap_pilot.json`, frozen with the gates and unchanged.

Power is a model estimate [E], not an FPGA measurement. AP5, AP6, AP7 and AP10 were scored on 2026-12-14, in one go,
on the student's six held-out runs (S1–S3, R1–R3; `model/ap_score_heldout.py`). AP9 passed on the board the same day.

## Verdict so far

| Gate | Result | |
|---|---|---|
| AP1 exact and safe | SEQ_AP built with AP_CTRL = 0: every existing bench passes (regression **68 of 68**, which includes the AP benches). Domains on, power-off simulation: **4,890 clips, 0 errors**; tb_cim_seq's full runs, tb_cim_stream, tb_cim_mic at k = 1, 2, 4 exact. Gate and domains on the new live-path bench tb_cim_ap at k = 1 and 16: the launch/skip sequence, `AP_F`, `AP_NSKIP_D` and every logit equal the frozen model; no skipped decision raises an interrupt. **All 7 broken variants caught** | pass |
| AP2 counters = prediction | Every counter equal on 8 of 8 benches (launches, skips, each domain's on-cycles and wakes, the cycles of every hop and run), with one correction of the frozen cycle rule for CPU starts that D4 itself holds behind a busy unit (below). By the rule as frozen: 7 of 8 benches equal; tb_cim_seq differs at its 3 held starts only | pass with the reported correction |
| AP3 real time | Worst hop **80,212 cycles** (prediction 80,212) ≤ 81,920 at 4.096 MHz, gate off and gate on; no overrun | pass |
| AP4 size | **2,430 gate equivalents** > 2,000 (+319 LUTs, +86 flip-flops, no DSP). The first build was 2,334 plus a DSP, removed (below) | **fail** (reported; the student chooses) |
| AP5 power | Mean quiet-room launch duty **0.218** (R1 0.050, R2 0.387; the pilot gave 0.069). Measured size, baseline: D4-AP20 **22.01 µW** (0.787 × U today 27.96), D4-APU **11.00 µW** (0.393 ×). At 4.096 MHz: 24.25 (0.905 ×) and 11.70 (0.437 ×) against 26.80. (a) and (b) hold in both variants | **pass** [E] |
| AP6 spoken | Pooled S1–S3, F20: **117 of 150** keywords correct with the gate against 119 without (limit 117.5); alarms 10 against 11 (limit 12). Both lost keywords are in S2 (2 m) | **fail** by half a keyword (reported) |
| AP7 room | Pooled R1–R3 (9.42 h), reports with the gate against without: F20 511 vs 712, F40 614.5 vs 830.5, U 259.2 vs 353.2 | **pass** |
| AP8 streams | Recall unchanged for F20 and F40 at every RMS, −0.013 point at most for U; no design has more reports with the gate; the 10-decision reference check matches on all 21 streams | **pass** |
| AP9 board | Timing met (WNS +14.82 ns). AP_CTRL = 0: **60 sequencer runs bit-exact**, live k = 1, 2, 4 with **no overrun**, microphone recordings **0 decisions differ** from the golden model. AP_CTRL = 3, 15 min: **35,846 launched decisions and 9,104 skips equal `gate()`**, `AP_F`, `AP_NSKIP_D` and the count identity at every decision, **every logit equal to the golden model** | **pass** |
| AP10 latency | Median paired difference, F20 with the gate against today's U: **−0.21 s** (116 pairs; 1.35 s against 1.49 s; the pilot gave −0.17 s) | reported |

## Decision (student, 2026-12-14, after scoring)

1. **AP4 and AP6 are accepted as reported failures.** The level-gate rule is not tuned. A fixed gate, for example
   one with a minimum threshold (GMIN > 0), would be post hoc. To claim it would need a new frozen gate document and
   new held-out recordings.
2. **AP9 is run on the board,** so that the built design is verified on hardware. It passed the same day (under AP9).
3. **Domains-only becomes the default candidate:** AP_CTRL = 2, with the power domains on and the level gate off.
   This is a choice made after the gates were scored. Domains-only is not one of the frozen designs; its power is a
   model estimate [E] from `model/ap_domains_only.py`.

### The domains-only candidate

- **Output.** Every scheduled decision is launched, so the outputs equal D4's bit for bit, and its accuracy is
  today's U by construction. The simulations run with AP_CTRL = 2 show it:
  - AP1: 4,890 clips, 0 errors, and `tb_cim_mic` at k = 1, 2, 4 exact, with `PD_SIM` holding each domain's registers
    in reset while it is off;
  - AP2: the counters equal the prediction;
  - AP3: the worst hop with the gate off is 80,212 cycles, under the 81,920 limit at 4.096 MHz.
- **Power** [E] at U's cadence (k = 16), with the measured size of 2,430 GE. The size is that of the whole AP logic;
  the gate's share is not separated.

| Variant | U today | D4 + clock enables only | **Domains only** | Domains + gate at the quiet duty 0.218 |
|---|---:|---:|---:|---:|
| baseline | 27.96 | 26.53 | **13.63 (0.487 ×)** | 11.00 (0.393 ×) |
| 4.096 MHz | 26.80 | 26.42 | **14.70 (0.548 ×)** | 11.70 (0.437 ×) |
| all 19 energy-model variants | | | 0.166 – 0.601 × | |

- **Where the saving comes from.** Most of it is the domains, not the gate: 14.3 of the 17.0 µW saved in the
  baseline. The gate saves 2.6 µW more in quiet rooms, but it costs keywords at a distance (U: 106.75 → 104.25 of
  150 over S1–S3).
- **At k = 16 the gate can only lower power,** since its duty is at most 1. Its cost is accuracy only. At F20's
  cadence (k = 1) the domains alone do not pay: 64.03 µW against 27.96 for today's U.
- **The sensitivity is wide.** The ratio runs from 0.60 × with logic leakage of 20 pW/GE to 0.17 × with one tile per
  macro, but domains-only is below today's U in every variant.
- **What is still open:**
  - AP9 passed on the board (below). The FPGA has no power switches, so the board checks the domain controller's
    sequencing and the outputs, not the saving.
  - A board run with AP_CTRL = 2 itself would need a kwlog build with `AP_CTRL = 2`. It is not built.
  - The student's choice of the default design (`docs/DESIGNS.md` is unchanged; D4 remains the default until then).

## The design as built

As frozen, with these implementation choices:
- **Gate.** `cim_audio` keeps the tracker `F` (16 bits) and the counters; the threshold `g = (20 F) >> 3` goes to
  `cim_seq`, which checks `w_max < g` in the first cycle of `W_LOG` on a run that the hop controller started for a
  scheduled decision and gated (`ap_i` latched at the start). A skip turns the run into a window-path-only run.
  Registers `AP_CTRL` 0xC0, `AP_NSKIP` 0xC4, `AP_NSKIP_D` 0xC8, `AP_F` 0xCC. A skipped decision does not count in
  `AUD_STATUS`'s decision count.
- **Clock enables.** Every flip-flop of `cim_audio` outside `pdm_dec` is behind one enable: a sample, a hop-controller
  handshake, a CPU clear or an enable change. Measured on the live path: **0.106 % of cycles** (61,855 of 58.5 million
  at k = 1). The model assumed 10 %, so its saving is conservative.
- **Domains.** One controller in the endpoint with four channels (PD_FE, PD_CIM, PD_SEQ, and PD_ACT with PD_DWU, which
  have the same requests and releases), a 6-bit wake counter each, W = 64 (an endpoint parameter). A start waits
  until its domains are ready; the network of a launched run waits in a new state of `cim_seq` (`net_wait`) for
  PD_ACT/PD_DWU. In `cim_seq` the state that stays powered is on its own reset: the window path's block-maximum ring,
  pointer, `w_max`, `lmx16` and its flags, the logits, the class, the error flag and the layer.
- **Power-off simulation (`+define+PD_SIM`, `tb/ap_pd_sim.svh`).** The off domain's registers with a reset are held in
  reset (endpoint domain resets). Every storage element without a reset in the domain is overwritten with random data
  **whenever the domain turns off and whenever it turns on**, not every cycle as the gate document says. Nothing writes
  an off domain (the monitor stops the run otherwise), so this is observationally the same: any read while off, or
  after power-on before a write, returns random data. Overwriting 30,000 entries every cycle would have made the
  benches about a thousand times slower. The monitor checks every start (domains on for ≥ W cycles), every running
  unit, every ACT, depthwise-unit and engine access, and every CPU access.

## AP1: exactness and the broken variants

| Bench | Configuration | Result |
|---|---|---|
| `sim/run_all.sh` | the 54 earlier benches unchanged, plus 14 AP benches | 68 of 68 pass |
| 4,890 clips (`run_seq_allclips.sh appd`) | domains on, PD_SIM | 0 errors; ACT/DWU off or on 9,781 times |
| `tb_cim_seq` (`appd`) | full runs (20 clips, FEAT ring, held FEAT write, held front-end and sequencer gos, synthetic sets) with domains | 0 errors |
| `tb_cim_stream` (`appd`) | CPU-started front-end and sequencer, 150 hops | 0 errors |
| `tb_cim_mic` (`appd`) | k = 1, 2, 4 at 15.36 MHz | 0 errors |
| `tb_cim_ap` | gate (AP_CTRL = 1) and gate + domains with PD_SIM (3), k = 1 and 16 | k = 1: 113 launched, 28 skipped; k = 16: 8 launched, 1 skipped; all exact |

`tb_cim_seq`'s stop-after-layer runs read ACT, and part 4's CPU X write, CPU passes and "sequencer waits for a CPU
pass" use the engine from the CPU, so they run with AP_CTRL = 0 (the frozen CPU-access rule). The held FEAT write and
the held front-end and sequencer gos of part 4 run with the domains on.

The `tb_cim_ap` stimulus (`model/gen_ap_vectors.py`): a noise floor, the GSC keyword "left", the floor, then a loud
onset that starts inside hop 177 = 49 + 16 × 8, so that this hop's window maximum reaches the threshold and the
previous hop's does not.

Broken variants (`sim/run_ap_mutants.py`), each built into `tb_cim_ap` (the domain ones with PD_SIM):

| | Variant | Caught by |
|---|---|---|
| (a) | PD_ACT released one cycle before the network's last ACT access (L8, position 124, chunk 8 of 9) | the monitor: an ACT access with PD_ACT off |
| (b) | the front-end starts at its request, without the W wait | the monitor: a start on a domain on for < W cycles |
| (c) | the gate compares the previous hop's window maximum (checked at `W_PUSH`) | a decision at the wrong hop, wrong `AP_NSKIP_D` and `AP_F` |
| (d) | the tracker's down step is 1 × st | wrong `AP_F` and launches from the first decision |
| (e) | a skipped decision sets `pend` | an extra interrupt, wrong decision count |
| (f) | the logits in PD_SEQ | zero logits after every decision |
| (g) | the lraw output buffer in PD_FE | wrong logits from the first decision |

Variant (b) was first caught only by a hang: the front-end is still held in reset at the early start, so it never
runs. The monitor then gained its start checks and now stops the run at that start.

## AP2: counters against the prediction

`sim/ap2_check.py <run with domains> <same stimulus with AP_CTRL[1] = 0>`, both with `tb/energy_counters.sv`:

| Bench | Runs | Domain wakes FE / CIM / SEQ / ACT+DWU | Worst hop | Equal |
|---|---|---|---:|---|
| `tb_cim_ap` k = 1 | 190 hops, 113 launched, 28 skipped | 189 / 190 / 190 / 113 | 80,212 | yes |
| `tb_cim_ap` k = 16 | 190 hops, 8 launched, 1 skipped | 189 / 190 / 190 / 8 | 80,212 | yes |
| `tb_cim_mic` k = 1, 2, 4 | 150 / 200 / 200 hops | e.g. k = 1: 149 / 150 / 150 / 101 | 80,212 | yes |
| `tb_cim_stream` | 197 CPU-started sequencer runs | 149 / 346 / 197 / 101 | | yes |
| `tb_cim_seq` | 56 CPU-started runs | 2 / 26 / 26 / 26 | | yes, with the correction |
| 4,890 clips | 4,890 CPU-started network-only runs | 0 / 4,890 / 4,890 / 4,890 | | yes (no held start) |

**The correction.** The frozen rule (the gate document's cycle table, `hopcim_ap.WAKES`) says every start comes W
cycles after its request. Three CPU gos in `tb_cim_seq` are held by D4 itself behind a busy unit: a front-end go
during a sequencer run (67,786 cycles), a sequencer go behind a CPU pass (13), a sequencer go during a front-end frame
(7,512). The domain wakes during the hold, and the RTL starts the unit at max(request + W, the end of the hold). The
rule as frozen did not cover held starts; the live path never holds one. With the rule corrected to max(W, hold),
every counter of every bench is equal. By AP2's own wording this difference is a model defect, reported here; no
threshold moved.

## AP3: real time

Hop monitor at the 4.096-MHz divider, k = 1:

| | Worst hop | Overrun |
|---|---:|---|
| (i) gate off, domains on (`tb_cim_mic`) | 80,212 | none |
| (ii) gate and domains on (`tb_cim_ap`) | 80,212 | none |
| the same (`tb_cim_mic`, decisions skipped by the gate count as its errors) | 80,212 | none |
| reference: gate only (`tb_cim_ap`, AP_CTRL = 1) | 80,020 | none |

80,212 = D4's 80,020 + 3W, the frozen prediction.

## AP4: size

Vivado 2024.1, out of context (`syn/ooc.tcl`), xc7a100t at 15 MHz, the endpoint with `SEQ_AP` against D4 on the same
source:

| | D4 | D4 + AP | Added |
|---|---:|---:|---:|
| Logic LUTs | 8,632 | 8,953 | +321 |
| LUTs as memory | 640 | 638 | −2 |
| Flip-flops | 6,787 | 6,873 | +86 |
| DSPs | 147 | 147 | 0 |
| Setup slack | +41.8 ns | +40.9 ns | |

**2,430 gate equivalents at 6 per LUT and per flip-flop: over the 2,000 limit.**
- The first build was 2,334 plus one DSP: Vivado put the threshold's multiply by 20 into a DSP, which the energy model
  counts as 1,500 gate equivalents and AP4's rule does not count at all. `use_dsp = "no"` keeps it in LUTs (20 F =
  16 F + 4 F); the function is unchanged. Both builds are in `syn/` (`…SEQ_AP1_dsp` is the first).
- The added flip-flops are as designed: the tracker (16 + 1), the two skip counters (32), the domain controller (24 +
  4), `AP_CTRL` (2), the gate and network-wait flags (3); 4 more are synthesis duplicates.
- The LUT difference includes Vivado's own variation. The decimator, whose RTL is unchanged, has +99 LUTs in the AP
  build against D4 (987 → 1,086), and `cim_fe`, also unchanged, 4 more flip-flops; synthesis-only builds of
  `cim_audio` alone put the tracker and counters at about 40 LUTs. AP4's rule takes the whole endpoint's
  difference, so 2,430 stands.
- Power impact: 930 gate equivalents more than the model's 1,500 add 0.05 µW (below).

By the decision rule, AP4's failure is reported and the student chooses.

## Held-out recordings

**A first attempt was discarded before any scoring.** On 2026-11-28, from 13:18, the student recorded S1–S3 and
started R1, all six commands pasted into one terminal. No gate was applied to these runs and nothing was scored.
- The spoken runs were clean (13,299 hops each, nothing lost).
- The hop-maximum levels showed that S2 and S3 had not met their conditions. S2's speech peaks equalled S1's (99th
  percentile 579 against 562), so it was not at 2 m. S3's background equalled the quiet runs' (lower quartile 69, the
  same as S1's), so no background sound was audible.
- The prompted firmware prints "20–50 cm from the board" on every run. That text is fixed from earlier runs, and it
  may have misled the setup.
- R1 was stopped after 1 h 45 min, so that the room runs could be set up one at a time. R2 was interrupted while the
  board was being programmed.

The student chose to record all six again and to delete the first attempt. Its SHA-256 prefixes, of frames.bin: S1
`97531c70adc89a4b`, S2 `b6995674bd79c89c`, S3 `5735ef2871714f28`, R1 (partial) `277e58d8a64edd8e`.

From the second attempt on, each run is checked right after it ends, before the next is set up. The check is
`model/ap_heldout_check.py`: integrity, firmware and bitstream, duration, and the level conditions. It applies no
gate.

The second attempt (all six OK by 2026-12-14; then scored in one go):

| Run | Recorded | Background | Speech peaks | Check |
|---|---|---|---:|---|
| S1 | 2026-11-28 23:12 | 63 | 385 | OK |
| S2 | 2026-11-28 23:19 | 37 | 123 (0.32 × S1) | OK |
| S3, take 1 (`ap_s3_bad1`) | 2026-11-28 23:29 | 49 | 271 | too soft at the board |
| S3, take 2 | 2026-11-28 23:40 | 51 | 327 | too soft at the board |
| R2 | 2026-11-29 00:12–04:22 | 10 | 29 | OK (4.17 h) |
| R1 | 2026-11-29 23:35–2026-11-30 03:46 | 46 | 117 | OK (4.17 h) |
| S3, take 3, talk (`ap_s3_bad3`) | 2026-12-14 14:37 | 26 | 241 | too soft (2 × rule) |
| S3, take 4, music (`ap_s3`) | 2026-12-14 | 56 | 363 | **S3** (below) |
| S3, take 5, loud music (`ap_s3_loud`) | 2026-12-14 | 234 | 916 | extra, outside AP6 |
| R3, music (`ap_r3`) | 2026-12-14 15:08–16:13 | 195 | 821 | OK (1.08 h; frames.bin `c211ee0ed44a6f64`) |

- **S3:** in both takes, background sound triggered reports while the speaker was silent: 21 and 34 of them,
  against 6 in S1. But the level during those silences was no higher than S1's with nothing playing (median 66 and
  70, against 75). So the sound did not reach the background condition at the board.
- **R2:** its background of 10 is the lowest of any run. It is a genuinely quiet room, not a dead microphone: the
  half-hour medians vary between 10 and 16, and events up to 3,203 occur.
- **A fix to the check:** at first it took one quiet reference from all quiet runs, so R2's very quiet room lowered
  the bar for S3. The spoken and room references are now kept apart, and S3 and R3 must reach twice the larger of
  the two.
- **R1:** the first two attempts (2026-11-29 23:28 and 23:32) programmed the board, but OpenOCD reported
  `dtmcontrol is 0`, so no firmware was loaded and nothing was logged. SW0 (`jtag_trst_ni`) had been left down after
  the board was carried back from the R2 room. With SW0 up, the third attempt ran normally.
- **S3, takes 3 and 4 (2026-12-14):**
  - *Takes 1 and 2 were deleted by the student,* unscored, and their hashes were not kept.
  - *Take 3 (talk) was heard:* 140 reports, 37 while the speaker was silent. But the room floor that day was far
    lower than on 2026-11-28: the 10th percentile during silences was 16, against 53 in S1. So the check's "2 ×
    another day's quiet floor" could not judge it.
  - *Take 4 played continuous music 30–50 cm from the board.* During silences the level was 54 (lower quartile) and
    76 (median), two to three times that day's quiet floor. That equals S1's room noise and is about 14 dB below
    the keyword peaks (363).
- **The S3/R3 check was relaxed after seeing these takes,** from ≥ 2 × the larger quiet reference to ≥ the spoken
  quiet reference (50). The frozen gate document gives no level number ("TV, music or talk at conversational
  level"); the 2 × rule was a setup heuristic added after the freeze, and it is disclosed here as changed post hoc.
- **What S3 therefore tests:** a conversational-level music background whose level is about 14 dB below the
  keywords. That is above the gate's level limit (about 8 dB of peak over the floor quartile), so S3 tests the level
  limit only weakly. A background within 8 dB of the keywords is not covered by the held-out set.
- **A stronger S3, decided 2026-12-14 before it was recorded and before any scoring.** The student asked to improve
  S3. Take 4 is kept as `ap_s3_take4` (13.6 dB margin: keyword peaks, the 99th percentile of hop maxima, over the
  median hop maximum while the speaker is silent). A new S3 targets a margin of 6–10 dB, which brackets the gate's
  limit of about 8 dB. For reference, S2 at 2 m in a quiet room already has 8.5 dB. The first take with a margin in
  6–10 dB becomes S3, whatever AP6 then shows; a take outside the range is re-recorded. `ap_heldout_check.py` prints
  the margin.
- **Take 5 (loud music, 15–25 cm), and the final choice of S3 (2026-12-14, before any scoring).**
  - *By the pre-registered measure, take 5 qualified,* with a margin of 9.0 dB. But that measure was wrong under
    loud music: the run's 99th percentile (916) was the music's own peaks, as the silent-only 99th percentile
    (899) shows.
  - *The corrected measure* compares the loudest hop in the 2.5 s after each word prompt with the loudest hop of
    equally long windows while the speaker is silent (40 sliding windows per run). It gives S1 9.4 dB, S2 4.9 dB,
    take 4 5.7 dB and take 5 −0.2 dB: in take 5 the keywords were buried in the music.
  - *Music does not stress the gate:* its peaks alone keep each window above 2.5 × the floor quartile. The gate's
    weak case is a steady noise (low crest factor), which the frozen held-out set does not include.
  - *The student chose (2026-12-14): **S3 = take 4*** (`ap_s3`, SHA-256 prefix `d377067ff321acbc`). It is the
    frozen condition, conversational-level music, at 5.7 dB by the corrected measure. Take 5 is kept as
    `ap_s3_loud` (`1172b180821241b0`) and reported next to AP6 as an extra condition, outside its pass/fail. The
    rule's 6–10 dB target was itself set after the freeze; this choice is disclosed as made post hoc, with no run
    scored.

## AP5: power — pass [E]

AP5 is priced at the mean of R1's and R2's launch duties, each room weighing the same, with AP4's measured size
(2,430 GE; `hopcim_ap.AP_GE` set at run time by `ap_score_heldout.py`, the frozen file unchanged):

| Run | Hours | Gate launch duty | Per hour |
|---|---:|---:|---|
| R1 (usual room, quiet) | 4.17 | 0.050 | 0.043, 0.047, 0.050, 0.057, 0.063 |
| R2 (second room, very quiet) | 4.17 | 0.387 | 0.473, 0.384, 0.340, 0.377, 0.233 |
| **mean of R1 and R2 (AP5)** | | **0.218** | |
| R3 (music, reported only) | 1.08 | 0.643 | 0.635, 0.738 |

| Variant | Duty | U today | D4-AP20 | D4-APU | (a) AP20 < U | (b) APU ≤ 0.5 U |
|---|---:|---:|---:|---:|---|---|
| baseline | 0.218 | 27.96 | **22.01** (0.787 ×) | **11.00** (0.393 ×) | yes | yes |
| 4.096 MHz | 0.218 | 26.80 | **24.25** (0.905 ×) | **11.70** (0.437 ×) | yes | yes |
| baseline, R3 | 0.643 | 27.96 | 44.85 (1.604 ×) | 12.43 (0.445 ×) | no (reported) | yes (reported) |
| 4.096 MHz, R3 | 0.643 | 26.80 | 50.28 (1.876 ×) | 13.33 (0.497 ×) | no (reported) | yes (reported) |

- **AP5 passes in both variants.** With the frozen size (1,500 GE) the powers are 0.05 µW lower and the outcome is
  the same. Every other energy-model variant is in `model/ap_heldout_result.json` (`price`). The ablation (D4 with
  clock enables only, no gate and no domains) is unchanged by the held-out data: k = 16 26.53 µW.
- **The duty is three times the pilot's (0.218 against 0.069), and condition (a) has little margin.** At the frozen
  break-even of 0.33 (0.26 at 4.096 MHz), D4-AP20 stops beating today's U. The mean passes, but R2 alone (0.387) is
  above both break-evens. R3's music keeps the gate open 64 % of the time, so D4-AP20 costs 1.6 × U there.
- **The very quiet room opens the gate most, not the least** (an observation after scoring; no rule was changed).
  The threshold is 2.5 × a tracked lower quartile of the hop maxima, with no absolute floor (GMIN = 0). In R2, whose
  quiet level was 10 (R1: 46), small sounds clear a threshold of about 25. A non-zero GMIN would bound this; that would be
  a change after the freeze.
- (b) holds at every duty, as the frozen document predicted: it tests the domains and the measured cycles, not the
  gate.

Before the held-out data, the measured size changed the prediction at the pilot duty by +0.05 µW:

| | Size | U today | D4-AP20 at duty 0.069 | D4-APU at 0.069 | AP20 < U up to duty | APU ≤ 0.5 U up to |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 1,500 (frozen) | 27.96 | 13.93 (0.498 ×) | 10.45 (0.374 ×) | 0.330 | every duty |
| baseline | 2,430 (measured) | 27.96 | 13.98 (0.500 ×) | 10.50 (0.375 ×) | 0.329 | every duty |
| 4.096 MHz | 2,430 (measured) | 26.80 | 15.10 (0.563 ×) | 11.13 (0.415 ×) | 0.260 | 0.661 |

## AP6: held-out spoken runs — fail

Pooled over S1–S3 (150 keyword prompts; `score-spoken`). Correct keywords out of 150, and other-word plus quiet
alarms (phase means for U):

| Design | Correct, no gate | Correct, gate | Alarms, no gate | Alarms, gate |
|---|---:|---:|---:|---:|
| **F20 (AP6)** | **119** | **117** (limit 117.5) | **11** | **10** (limit 12) |
| F40 | 118.5 | 117.5 | 10 | 9.5 |
| U | 106.75 | 104.25 | 7.94 | 7.94 |

Per run, F20 correct out of 50 (no gate → gate): S1 49 → 49, **S2 32 → 30**, S3 38 → 38. F40: 49 → 49, 30.5 → 29.5,
39 → 39. U: 47.13 → 46.88, 24.25 → 22.00, 35.38 → 35.38.

- **AP6 fails by half a keyword.** The alarm condition holds.
- **F20's outcome changed in four trials:**
  - S2 "on": correct → nothing. Peak hop maximum 136 against a threshold of 87–150; the gate was open for 45 of 200
    decisions.
  - S2 "no": correct → nothing. Peak 133 against 77–142; open for 116 of 200.
  - S2 "marvin" (other word): an alarm removed.
  - S3 "stop": a wrong report removed.

  The gate lost 2 keywords and gained none. On its own that is not significant (a paired count of 2 to 0), but AP6
  was frozen as a threshold, not a test, so it fails.
- **Both losses are soft speech at 2 m.** The words reached only about 1.5 × the threshold, so the gate skipped some of
  the decisions F20 needed. By the corrected margin measure, S2's keywords stood 4.9 dB over its silences, below the gate's
  limit of about 8 dB. Music (S3) cost nothing.
- **By the frozen decision rule,** the gate rule does not generalise beyond the pilot data for soft, distant speech.
  Any change to the rule (a lower A8, or a different floor) would be post hoc and reported as such.
- **Extra, outside AP6: take 5 (`ap_s3_loud`, keywords buried in loud music).** F20 16 → 13 of 50, alarms 8 → 6; F40
  17 → 13, 9 → 7; U 11.88 → 9.06, 7.13 → 3.88. Without the gate the network itself hears a third of the keywords;
  the gate loses a few more.

## AP7: held-out room runs — pass

Pooled over R1–R3 (9.42 h; `score-room`), reports (phase means) with the gate against without; the limit is 1 more:

| Design | No gate | Gate | |
|---|---:|---:|---|
| F20 | 712.0 | 511.0 | pass |
| F40 | 830.5 | 614.5 | pass |
| U | 353.2 | 259.2 | pass |

Per run, reports per hour without → with the gate:

| Run | F20 | F40 | U |
|---|---|---|---|
| R1 | 0 → 0 | 0 → 0 | 0 → 0 |
| R2 | 2.64 → 2.16 | 5.04 → 4.68 | 2.30 → 2.07 |
| R3 | 647 → 464 | 747 → 549 | 317 → 231 |

The quiet rooms give 0–5 reports per hour. Music gives hundreds, all of them false (nobody spoke). That is the
network, not the gate, which removes about 28 % of them. (`score_room` names the gate's duty "F20 launch duty";
its ungated "F20" entries are overwritten by that name, which affects the per-run duty print only, not any score.)

## AP10: latency (reported)

From prompt to the first correct report, paired per keyword (116 pairs over S1–S3): F20 with the gate 1.35 s
(median), today's U 1.49 s, **median paired difference −0.21 s** (the pilot gave −0.17 s). F20 with the gate reports
faster than U, as in the pilot.

## AP8: held-out streams

21 new streams (`model/ap_heldout/`, seeds 901–907 at RMS 30, 100, 300), generated after the freeze
(`model/hopcim_ap_heldout_streams.log`), scored once (`model/hopcim_ap_ap8.log`, `model/ap8_result.json`):

| | Recall r30 / r100 / r300 | Speech reports/h | Noise reports/h | Launch duty: words / speech / noise |
|---|---|---:|---:|---|
| F20 | 91.20 / 87.05 / 82.69 | 486.0 | 6.0 | 100 % |
| F20 + gate | 91.20 / 87.05 / 82.69 | 486.0 | 6.0 | 67.8 / 86.3 / 49.6 % |
| F40 | 91.85 / 87.69 / 84.08 | 484.0 | 10.0 | 100 % |
| F40 + gate | 91.85 / 87.69 / 84.08 | 483.5 | 10.0 | 67.8 / 86.3 / 49.6 % |
| U | 90.28 / 85.14 / 81.66 | 117.2 | 3.5 | 100 % |
| U + gate | 90.26 / 85.13 / 81.66 | 116.2 | 3.5 | 67.8 / 86.3 / 49.6 % |

The one report of slack added in the second review was not needed: no design reported more with the gate.

## AP9: board — pass

- Bitstream `planenest/hw/bitstreams/xheep_nexys_bscan_cim128kap.bit` (`xheep/build.sh ~/xheep-ap ap`, 31 min;
  sha256 `b34748d87a8539c4…`): 44,214 LUTs (69.7 %), 41,249 registers, 83.5 block-RAM tiles, 148 DSPs. **Timing met at
  the system clock** (15.36 MHz): WNS +14.82 ns, WHS +0.229 ns (D4: +16.18, +0.229). Vivado's design-wide summary is
  not met only on the crossing to X-HEEP's unused SPI-slave clock (−11.87 ns), as in D4 (−12.29) and S.
- With AP_CTRL = 0 the D4 firmware runs unchanged: `hopcim_seq_dwu_nexys.elf`, `hopcim_live{,_k2,_k4}_dwu_nexys.elf`,
  `hopcim_micrec{,_k2,_k4}_dwu_nexys.elf`.
- Board commands (the student's):
  ```bash
  cd ~/APlus_Project/planenest/hw
  ./board_run.sh hopcim_seq_dwu_nexys.elf bitstreams/xheep_nexys_bscan_cim128kap.bit 120     # 60 runs, AP_CTRL = 0
  TAG=_dwu ./board_khop.sh 42 bitstreams/xheep_nexys_bscan_cim128kap.bit                     # live k = 1, 2, 4; microphone
  BIT=bitstreams/xheep_nexys_bscan_cim128kap.bit ./board_kwlog.sh hopcim_kwlog_ap_nexys.elf \
      ~/APlus_Project/hopcim_recordings/ap9_run1 900                                         # AP_CTRL = 3, 15 min
  ```
- With AP_CTRL = 3: `hopcim_kwlog` built with `-DCIM_DWU=4 -DKWLOG_AP=1 -DKW_TEST=0` logs a 'G' frame (hop, `AP_F`,
  `AP_NSKIP_D`) with every decision, and applies the frozen firmware rule for skips. `model/ap9_check.py` checks every
  AP9 condition on the log.
- **The gate document's firmware cannot pass AP9 alone.** It names the no-audio kwlog, but AP9 also asks that the
  logits equal the golden model, which needs the audio. Two variants are built:
  - `hopcim_kwlog_ap_nexys.elf`, with audio: every AP9 check, but the audio of the run (about 10 minutes of the room)
    is logged, and is never uploaded;
  - `hopcim_kwlog_ap_noaudio_nexys.elf`: every check except the golden logits.
  The student chose the build with audio (2026-12-14).
- The kwlog source change is guarded: the default no-audio build reproduces `hopcim_kwlog_noaudio_r5_nexys.elf`'s
  loadable image byte for byte (`dbe0ece7…`), so the held-out runs' firmware is unaffected.
- **Board run, 2026-12-14 (student):**
  - *Bitstream and firmware:* `xheep_nexys_bscan_cim128kap.bit` (`b34748d87a8539c4…`); `hopcim_kwlog_ap_nexys.elf`, the
    build with audio (`9289478ec9ae142c…`).
  - *AP_CTRL = 0:*
    - `board_run.sh hopcim_seq_dwu_nexys.elf`: 60 runs, 0 with wrong logits or class, 20 of 20 equal to the golden
      model and to the label; sequencer 67,856 cycles per inference, as on D4.
    - `board_khop.sh` (TAG `_dwu`): live k = 1, 2, 4 for 42 s each, overrun 0. Microphone recordings against the
      golden model: 25, 13 and 7 decisions with the window inside the recording, 0 differ.
    - The "missed while printing" counts are the UART print's, as on D4.
  - *AP_CTRL = 3:* `hopcim_kwlog_ap`, k = 1, 900 s (2026-12-14 23:04–23:20; `hopcim_recordings/ap9_run1`, frames.bin
    `b2d81ffa3434df85`). It logged 44,999 hops with no byte skipped and no audio lost. `model/ap9_check.py`
    (`model/ap9_result.json`):
    - 35,846 launched decisions and 9,104 skips, exactly `hopcim_ap.gate()` (0 extra, 0 missing);
    - `AP_F` and `AP_NSKIP_D` differ at 0 decisions, and the count identity differs at 0;
    - logits equal to the golden model at all 35,846 launched decisions;
    - the firmware's 167 reports equal the offline F20 + gate rule.

    The capture's "decisions lost 9104" counts the skipped decisions, which have no 'D' frame by design; it equals
    the expected skips. The launch duty was 0.797, with keywords spoken during the run (as asked) and the room's own sounds. The run's audio
    stays local and is never uploaded.

## Notes

- **X-HEEP.** Patch 0009 adds the flag `use_cim_ap`. Fresh trees from `xheep/setup.sh` pass `xheep/check.sh` for all
  three configurations (`generated*.sha256` re-recorded: only `tb/testharness.sv` changes). The working tree
  `planenest/hw/x-heep` was already behind the series before this work (patches 0007 and 0008 missing, the ResNet8
  apps copied instead of linked); it was left as it was, and the AP builds use the fresh tree `~/xheep-ap`.
- **A bench artifact at 4.096 MHz.** `tb_cim_ap`'s end wait (100,000 cycles) outlasted a 4.096-MHz hop and caught one
  decision beyond the vectors; it now waits less than one hop at any clock (unchanged at 15.36 MHz).
- **A regression incident.** A bench script was edited while the first regression ran, which broke six mic benches
  in flight (their simulations had passed). The regression was rerun on the final RTL: 68 of 68.

## Reproduce

```bash
cd hopcim/model
~/venvs/planenest/bin/python hopcim_ap.py heldout-streams                 # AP8 data (after the freeze only)
~/venvs/planenest/bin/python hopcim_ap.py score-streams --json ap8_result.json
~/venvs/planenest/bin/python gen_ap_vectors.py
~/venvs/planenest/bin/python ap_heldout_check.py                          # the six held-out recordings: all OK
~/venvs/planenest/bin/python ap_score_heldout.py --json ap_heldout_result.json   # AP5, AP6, AP7, AP10 (hopcim_ap_heldout.log)
~/venvs/planenest/bin/python ap_domains_only.py --json ap_domains_only.json      # domains-only candidate [E] (ap_domains_only.log)
cd ..
bash sim/run_all.sh 6                                    # AP1 regression, 68 benches
bash sim/run_seq_allclips.sh appd                        # 4,890 clips, domains, PD_SIM
python3 sim/run_ap_mutants.py                            # the 7 broken variants
EC=1 bash sim/run_ap_tb.sh 1 3; EC=1 bash sim/run_ap_tb.sh 1 1
~/venvs/planenest/bin/python sim/ap2_check.py sim/logs/ap_tb_k1_c3_ec.log sim/logs/ap_tb_k1_c1_ec.log   # AP2, per bench
HOPMON=1 bash sim/run_mic_tb.sh cim 4 1 appd; HOPMON=1 bash sim/run_ap_tb.sh 1 3 4 pd                   # AP3
vivado -mode batch -source syn/ooc.tcl -tclargs cim_endpoint FE_DED=0 PDM_CLKDIV=15 SEQ_S=1 SEQ_DWU=4 SEQ_AP=1   # AP4 (and SEQ_AP=0)
```

# Digital NOR-flash HopCIM, version 2: results

Branch `hopcim-digital-nor-cim`, on top of version 1 (`53cd055`).
- **Plan:** fixed before any version-2 RTL in `NOR2_GATES.md`, commit `0578790`, frozen with `NOR2_GATES.sha256`.
- **Design:** `NOR2_DESIGN.md`. **Version 1:** `NOR_GATES.md`, `NOR_DESIGN.md`, `NOR_RESULTS.md` (unchanged).
- **Original HopCIM:** `50aff35`, in the main worktree, untouched (`BASELINE.md`).

Labels:
- [M] measured, by RTL simulation, the SoC model, synthesis or the board.
- [E] HopCIM's 28-nm energy model, about ×2 uncertain.
- [A] an analytical estimate with the assumptions stated.
- [D] a value from the memory partner's NOR-flash deck (`ShareToNYCU.pptx`, kept out of git).

**No physical flash behaviour was measured.** The FPGA's block RAM stands in for the flash arrays. Every flash time
is [D] or [A], every flash energy figure is [A], and the reliability tests check how the *architecture* reacts to
modelled faults, not how often a real cell fails.

## 1. Summary

The student asked for two things on 2026-12-27: use the partner's NOR behaviour model, and make the flash version
correct where version 1 failed (N3 and N8). Both are done.

- **The partner's model is in the RTL.** `nor_pim_array` is the deck's `mem_array_model_burst` made clocked and
  synthesizable: 256-bit pages, burst reads, a write that replaces the page, memory that starts at 0. The engine
  reads each tile as one burst of 8 pages from 4 arrays. The weights live only in the flash; every pass reads them
  from there.
- **N3 is resolved.** The differential test, as written in version 1's gate, passes with no exception. On all four
  benches every engine pass, depthwise result, logit and class is identical to the original's: 1.26 million engine
  passes, 1.23 million depthwise results and 3.7 million trace lines. Unprogrammed pages now read 0, as on the original.
- **N8 is resolved.** Every page carries a SECDED code. The single-read flip that version 1 could not see is now
  corrected and counted: exactly 1 corrected read, and the outputs are exact. Every single-bit fault tested is
  corrected (12,625 corrected reads for a flip on every read). Two wrong bits in a page are flagged. The control
  without ECC shows the version-1 behaviour again.
- **The rest of the verification is unchanged, and passes.**
  - The regression: 68 of 68.
  - 4,890 clips, twice, all exact.
  - The four proof sets: every verdict is the original's.
  - Every mutant gets the original's verdict.
  - The other four networks pass, and the layer-shape sweep's cycle files are byte-identical to the original's.
  - The 15 SoC runs give the original's PASS lines and CPU-active cycles; only the weight-loading times differ.
  - The FPGA bitstream builds and meets timing on the system clock: +5,322 LUTs, 2 block-RAM tiles fewer.
  - On the board, the 60 sequencer runs are exact at 67,856 cycles, and the log equals the original's except the
    one-time setup (346,063 cycles against 314,968); the live microphone path never overruns.
- **Cost.**
  - Sensing: 1.45–6.39 µJ per inference [M × A], against 1.013 µJ [E] for the original's whole network. Power at U
    is 31.4–53.9 µW against 27.96 µW (×1.12–1.93) [E + A].
  - A weight write: 13 cycles per 32-bit word instead of 1 (a read-modify-write of a 256-bit page).
  - Logic: the engine's flash with its ECC takes about 6,000 LUTs in synthesis; the whole chip grows by 5,322 LUTs [M].

**All 13 gates pass**, the board (V12) included: the student ran it on 2026-12-27 (§2, §8). One prediction was
missed and is reported: the bitstream uses 81.5 block-RAM tiles, not 83.5 ± 1 (deviation 9).

## 2. Gates

| Gate | Result | Verdict |
|---|---|---|
| **V1 Baseline** | Run last, after every other gate: the main worktree's fingerprint equals the one taken at the start, 90 lines (`sim/nor_fingerprint.sh`, `sim/logs/nor_fingerprint.txt`); `git diff 53cd055` on version 1's `NOR_GATES.md`, `NOR_DESIGN.md`, `NOR_RESULTS.md`: 0 lines; `NOR2_GATES.sha256` checks | **pass** |
| **V2 Model, unit** | `tb/tb_nor_flash.sv`, 58 of 58 checks (`sim/logs/nor2_unit.log`). (a) Read latency 1, 2, 2, 4 cycles for (244.141 ns, 200 ns), (244.141, 300), (195.313, 300), (65.104, 200), as required. (b) Bursts of 1–16, back to back, on 5 array configurations (L, I) = (1,1), (2,1), (3,1), (4,1), (2,2) and the 4 flash configurations: every word at request + L + j·I, consecutive addresses, `rd_last` with the last word only; 1,088 page reads counted per flash (4 arrays × 272). (c) Writes overwrite: 32 bits flip in both directions; 300 random words in random pages read back exactly; busy 13, 15, 17, 41 cycles = 2L + P + 2 in every write. (d) Every page reads 0 at the start with no ECC event; an erased sector reads 0 and the others are unchanged. (e) Weak cells needing 2 and 4 loops pass with 2 and 4 program operations counted (busy 24 and 46); one needing 5 sets the sticky error after 4, one failure counted, and the page still reads correctly through ECC. (f) 256-bit page: 266 of 266 single-bit errors corrected, each counted once; 35,245 of 35,245 double-bit errors flagged, none taken for a single; 64-bit word: 72 of 72 and 2,556 of 2,556; no read returned wrong data without UE. (g) Retention: 0 of 256 words differ after power-off and power-on. Fault modes: a flip on the next 2 reads gives CE = 2 and exact reads; one bit lost at power-on is corrected, two are flagged; a cell stuck at 0 fails its program verify after 4 loops and still reads correctly through ECC. The volatile control fails retention (256 words differ), as it must | **pass** |
| **V3 Regression** | 68 of 68 entries of `sim/run_all.sh` pass with default parameters (`sim/logs/regression.log`). The expected-fail entry (`!run_mic_tb.sh cim 4 1`: R6b overruns at 4.096 MHz) still fails, with overruns from decision 0, and so counts as a pass | **pass** |
| **V4 Differential** | Version 1's N3 exactly as written, no exception (`sim/logs/nor2_diff.log`). Against `git archive 50aff35`: sequencer (D4) **identical**, 440,330 lines (110,137 passes, 110,137 results, 220,000 DWU results, 56 runs); stream (D4) **identical**, 1,041,659 lines (268,231 passes, 505,000 DWU results); microphone (D4) **identical**, 1,031,632 lines (263,241 passes, 505,000 DWU results); ResNet8 **identical**, 1,230,856 lines (615,428 passes). Version 1 failed this gate on the sequencer bench (96 results on never-loaded tiles) | **pass** |
| **V5 All clips** | `d4`: 4,890 clips, 0 logit or class errors, 67,789 cycles each; engine page reads 391,356,480 = 4,890 × 80,032 (32 per pass). `appd`: 4,890 clips, 0 errors, 67,789 cycles each | **pass** |
| **V6 Mutation** | Sequencer sweep, mutants a–f: all six lines **identical** to the original's, error and run counts included; (b) not caught by the cycle counts, on both; W4 5 pass / 1 fail on both (`sim/logs/nor2_sweep_mutants.log`). `tb/indep` unchanged. Network mutants (`sim/logs/nor2_mutant_compare.log`): DNN-S 5, CNN-S 7, anomaly detection 6 and ResNet8 7 verdict lines, all **identical**, error counts included; HopCIM-AP: 7 of 7 caught on both, three lines differ only in the cycle of the first error, 343,452 cycles later on the branch, which is exactly the longer weight loading (V13) | **pass** |
| **V7 Formal** | All four proof sets pass, and every verdict line is the original's (`sim/logs/nor2_formal_compare.log`). `prove.sh` F1–F5 (the timing contract at 128 and 512 tiles, three solvers, every broken variant caught); `prove_count.sh` C1–C6 (the cycle formula for all 1,557,284 legal dense and general layer records); `prove_net2.sh` R1–R7 (every mode; ResNet8 155,814 cycles in the proof's harness, every change caught by the same check after the same number of operations); `prove_seq.sh` Q1–Q7, "ALL PASS" (the KWS network 67,788 cycles for every input, longest run 72,505; 84 of 84 settings equal to the formulas; all 11 changes caught; both existing benches line for line equal to their logs with the checker bound). The lines that differ: the assertion counts (+3 per model: version 1's `n_swait` and `n_nor`, and `n_arr` for the arrays' write state; +1 more, `n_arrd`, in the sequencer's), the label "(with nor_flash.sv)", and in Q6's random simulation the cycle in which each change is caught and the number of common runs (32 instead of the original's 24; version 1: 30). Every change is caught by the same check, and every proof of a change fails on the same signals | **pass**, with the allowed harness changes (§4) |
| **V8 Engine timing** | Engine bench at L = 1, 2, 3, 4: 3,001 passes each, 0 value mismatches, 0 done-timing errors, 0 issue-interval errors (1,748–1,775 back-to-back starts); done at t0 + D + L + 4 and the next start at t0 + D + L − 1; the page-address assertion never fired; 96,032 page reads = 32 × 3,001 passes; 0 CE, 0 UE, 0 verify errors (`sim/logs/nor2_unit.log`) | **pass** |
| **V9 System** | (`sim/logs/nor2_system.log`) **(g)** The three power-domain benches pass with the flashes switched off 9 to 191 times, CE = UE = 0; all three FAIL with `NOR_VOLATILE`. **(h)** Microphone bench, conv1 page {tile 8, group 0}, array 0, bit 7, ECC on: a flip on every read **PASS**, CE 12,625 = reads changed; **a flip on a single read PASS, CE 1**; stuck at 0 **PASS**, CE 12,625 (the program verify of that page fails 8 times: the cell cannot hold the 1 it is given); stuck at 1 **PASS**, CE 0 (the stored bit is 1); two flipped bits: **flagged**, UE 12,625, sticky flag (the bench fails: reported, not gated); a flip in unused tile 12: PASS, CE = UE = 0 (never read); DW-store word 0: one flipped bit PASS with CE 202, two flagged with UE 202. **Control, `ECC` = 0:** the flip on every read FAILS; the stuck-at-0 cell FAILS and stuck-at-1 passes; **the single-read flip passes with nothing noticed**, version 1's result. **(i)** Engine passes 263,241 and store reads 37,269, both equal to the original's; engine page reads 8,423,712 = 32 × 263,241 | **pass** |
| **V10 SoC** | **15 of 15 runs give the original's PASS line** (`sim/logs/nor2_soc.log`): three Verilator models (S, D, dedicated front-end), unchanged firmware. Whole UART text against the original's: only the weight-loading lines differ. `cim_smoke` tile load 2,309 → 3,584 cycles (256 words); `hopcim_seq` setup 443,532 → 521,307 (all three models); `hopcim_mfcc` 8 tiles 20,555 → 28,715; `hopcim_net1` and `hopcim_net` 61 tiles 459,031 → 504,676; the stream and front-end runs 0 lines. Every CPU-active line is identical. `hopcim_net` first showed 14 more differing lines: the original's stored log is older than its firmware (deviation 13); against a fresh run of the original it differs in the loading line only | **pass** |
| **V11 FPGA** | The D4 live-audio bitstream builds in 2,249 s (`nor_work/bitstreams_nor2/xheep_nexys_bscan_cim128kdwu.bit`, sha256 `8cbfd858e8a63cc5…`). **The system clock meets timing:** 15.36 MHz, setup slack +13.952 ns, hold +0.229 ns, 0 failing of 106,916 endpoints (the original +16.176 and +0.229). LUTs 49,344, **+5,322 against the original, inside the predicted +3,000 to +6,000**; FFs 43,282 (+2,104); DSPs 148 (0). Block RAM 81.5 tiles, **outside the predicted 83.5 ± 1**, 2 tiles fewer (deviation 9). The only failing paths in the design are in X-HEEP's SPI-slave clock crossing, as on the original (deviation 12) | **pass**; BRAM prediction missed (reported) |
| **V12 Board** | Run by the student on 2026-12-27 with the version-2 bitstream (all 7 programming logs name `nor_work/bitstreams_nor2/…cim128kdwu.bit`, sha256 `8cbfd858…`) and the original's D4 firmware, unchanged. **60 sequencer runs:** 0 wrong logits or classes, classes 20 of 20 = golden = label, go → interrupt 67,856 cycles in all 60, CPU-active 9,669–9,671 (whole window) and 451 (streaming step). The log (`sim/logs/nor2_board_seq_dwu.uart.log`) differs from the original's board log (2026-11-23) in one line only, the one-time setup: 346,063 cycles against 314,968 (version 1: 529,347). **Live path:** 500 / 250 / 125 decisions per 10 s at k = 1, 2, 4, overrun 0, CPU-active 263–267 cycles per decision. **Microphone recordings:** 25 of 25, 13 of 13, 7 of 7 decisions equal the golden model, overrun 0 | **pass** |
| **V13 Energy** | 94 of 96 activity counters equal the original's; the two that differ count idle cycles during the longer weight loading (+343,452 each; version 1: +1,423,608). Page reads [M]: 80,032 per inference (the gate's prediction) and 369 store reads. Sensing per inference [M] × [A]: **1.45–6.39 µJ**, the engine alone 1.45–6.39 µJ, as predicted. Power: §3. ECC logic energy is not modelled | **pass** (as a report) |

**The other networks on version 2** [M] (`sim/run_nor_networks.sh`, `sim/logs/nor2_networks.log`). Each runs the
original's RTL bench and checks, unchanged:

| Network | Inputs | Result | Cycles per inference | Original |
|---|---|---|---|---|
| ARM DNN-S | 4,890 test clips + 2,000 stress inputs | logits SHA-256 = TensorFlow Lite Micro's (`cc41dce4…`, `77be1c71…`) | 990, every input | the same |
| ARM CNN-S | 4,890 + 2,000 | = TensorFlow Lite Micro's (`618c0880…`, `c92377d4…`) | 46,002, every layer as predicted | the same |
| Anomaly detection (ToyCar) | 48,608 real + 2,000 stress windows | output SHA-256 = the frozen value (`a7d3086c…`, `25b61cd9…`) | 2,756 | the same |
| ResNet8 | 10,000 CIFAR-10 test images | 0 wrong logits, classes or lost results | 155,814 | the same |
| Three networks on one bench (BT1) | — | pass, engine contract 0 violations | 67,789 (KWS) | pass |
| The CNN-S benches (G5 a) | — | all four benches pass | — | pass |

**The layer-shape sweep (the original's W1–W3) on version 2** [M] (`sim/logs/nor2_sweep.log`). The 12 test worlds,
26,450 runs of every legal dense and general layer shape, on the bench of version 1's deviation 11, now reduced to
the wait for ready (a write overwrites):
- every output byte is right: 0 wrong bytes in 10,260 programs and 13,225 runs per data set, 0 hung, 0 runs
  without exactly one done, 0 starts while the engine was not ready, 0 rewrite hazards;
- every cycle count equals the original's prediction, and all **12 cycle files are byte-identical** to the
  original's;
- the two largest worlds took 67 and 50 minutes, against 132 and 120 for version 1 (no erase any more), and about
  18 minutes for all 12 worlds on the original.

**Timing sensitivity** [M] (reported, not gated; `sim/run_nor2_sense.sh`, `sim/logs/nor2_sense.log`). The depthwise
store stays at L = 1 in every case (`NOR2_GATES.md` §2):

| Case | L, P | Network cycles (20 clips, all exact) | Worst hop, live audio (150 hops) | Cycles per 20-ms hop | Deadline | Engine weight loading (sequencer bench, 25,856 words) |
|---|---|---|---|---|---|---|
| 4.096 MHz, read 200 ns, write 2 µs (default) | 1, 9 | 67,789 | 80,020 | 81,920 | **met**, 1,900 cycles to spare; 101 of 101 decisions exact | 336,128 cycles (13 per word), 82 ms |
| 4.096 MHz, read 300 ns (slide 4) | 2, 9 | 70,290 | 82,671 | 81,920 | **missed**: 76 overruns, 75 of 101 decisions wrong | 387,840 (15 per word) |
| 5.12 MHz, read 300 ns | 2, 11 | 70,290 | 82,671 | 102,400 | met, 101 of 101 exact | 439,552 (17 per word) |
| 15.36 MHz (the FPGA's clock), read 200 ns | 4, 31 | 75,292 | 87,973 | 307,200 | met, 101 of 101 exact | 1,060,096 (41 per word) |
| 4.096 MHz, write 20 µs (slide 4) | 1, 82 | 67,789 | 80,020 | 81,920 | met, 101 of 101 exact | 2,223,616 (86 per word), 543 ms |

- Network cycles grow by exactly 2,501 × (L − 1), one cycle per engine pass, as in version 1. The results stay
  bit-exact for every L; only the deadline is lost.
- Slide 4's 300-ns read is enough to miss the deadline at 4.096 MHz; the next clock of the PDM divider, 5.12 MHz
  (+25 %), meets it.
- The write time changes only the one-time weight loading, not the inference.

## 3. Comparison: original, version 1, version 2

All three run the default design, D4 (baseline S with the digital depthwise unit on every depthwise layer), with
the same weights, vectors, golden outputs, benches and checks. Version 2 uses its defaults (L = 1, P = 9) unless a
row says otherwise.

| Metric | Original HopCIM (`50aff35`) | Version 1 (`53cd055`) | Version 2 (this) | Version 2 − original | Evidence |
|---|---|---|---|---|---|
| Classification accuracy, 4,890 GSC test clips | 91.80 % (reference accuracy, unverified) | 91.80 % | 91.80 %: every logit of every clip identical | 0 | [M] logits (V5) |
| Bit-exact against TFLite int8 | 4,890 of 4,890 clips | 4,890 of 4,890 | 4,890 of 4,890 | none | [M] V5 |
| Intermediate values against the original | — | 3 of 4 benches identical; the 4th differs on never-loaded tiles | **4 of 4 benches identical**: every engine pass, DWU result, logit and class | — | [M] V4 |
| Verification passed | 68 regression benches; 4 proof sets; mutants; 4,890 clips; SoC; board | The same, plus N7; N3 and one criterion of N8 failed | The same, plus V2, V8 and V9; all 13 gates pass, the board included | identical verdicts | [M] §2 |
| Inference cycles (network, go → interrupt) | 67,789 | 67,789 (C = 1) | 67,789 (L = 1); 70,290 at L = 2; 75,292 at L = 4 | 0; +2,501 × (L − 1) | [M] |
| Longest possible network run (proof over every input) | 72,505 | 72,505 | 72,505 | 0 | proof (V7, Q4) |
| Worst hop, live audio, 150 hops | 80,020 cycles | 80,020 | 80,020; 82,671 at L = 2 | 0 | [M] hop monitor |
| Lowest operating clock (worst hop / 20 ms) | 4.00 MHz, run at 4.096 MHz | 4.00 MHz | 4.00 MHz; 4.13 MHz at L = 2 (next PDM clock 5.12 MHz) | 0 at L = 1 | [M] |
| 20-ms deadline at 4.096 MHz | met, 1,900 cycles to spare | met | met, 1,900 to spare; missed with slide 4's 300-ns read | 0 at the defaults | [M] |
| CPU-active cycles | Per decision 9,677–9,679 (whole window), 459 (streaming step) | identical | **identical**: every CPU-active line of the three SoC models (22 lines each) | 0 | [M] SoC UART |
| Weight write | 1 cycle per word | program + verify: 46 cycles per word, erase before a rewrite | read-modify-write: 13 cycles per word (2L + P + 2), no erase | ×13 per word | [M] V2 |
| Weight loading, once at power-up | Design S in the SoC: setup 443,532; D4 on the board: 314,968 | S: 1,019,067; D4 board: 529,347 | S: 521,307; D4 board: **346,063** | S: +77,775 (×1.18); D4 board: +31,095 (×1.10) | [M] SoC UART, board (V12) |
| FPGA LUTs / FFs / BRAM tiles / DSPs (D4 live-audio bitstream) | 44,022 / 41,178 / 83.5 / 148 | 44,463 / 41,535 / 83.5 / 148 | **49,344 / 43,282 / 81.5 / 148** | +5,322 (+12.1 %) / +2,104 (+5.1 %) / −2 / 0 | [M] Vivado 2024.1 |
| System clock slack (15.36 MHz) | +16.18 ns | +15.776 ns | +13.952 ns (hold +0.229 ns) | −2.22 ns, still met | [M] |
| Weight memory (cells) | Engine 1,048,576 bits (SRAM-style, block RAM on the FPGA); DW store 512 × 56 = 28,672 bits | Engine 1,048,576 flash cells; DW store 512 × 64 = 32,768 cells (8 unused per word) | Engine 4 × 1,024 pages × 266 = **1,089,536 cells** (+40,960 ECC cells, +3.9 %); DW store 512 × 72 = **36,864 cells** (+4,096 ECC, +4,096 unused) | +40,960 engine cells, +8,192 store cells | design |
| Reliability of a read | — (SRAM; no check) | none: a wrong cell goes unnoticed | 1 wrong bit per page corrected and counted; 2 flagged | — | [M] V2, V9 |
| Volatility | Weights lost at power-off; HopCIM-AP keeps the weight array powered | Kept with no supply (behavioural model) | Kept with no supply (behavioural model) | — | [M] V9 (g), behavioural |
| Sensing energy per inference | Part of the macro: tile select 91.3 nJ, store reads 0.8 nJ | 1,395–6,154 nJ (8 senses of 1,024 bits per pass) | **1,449–6,395 nJ** (32 page reads of 266 bits per pass) | +1,357 to +6,303 nJ | [E]; [M] × [A] |
| Dynamic energy per inference (network) | 1,013 nJ | 2,316–7,075 nJ | 2,370–7,316 nJ | ×2.34–7.22 | [E] + [A] |
| Leakage (standby) power, D4 | 20.52 µW | 17.75 µW (weight and store cells need no supply) | 17.75 µW; flash periphery standby not modelled | −2.77 µW | [E]; [A] |
| Total power at U (one decision every 320 ms) | 27.96 µW | 31.17–52.78 µW | **31.42–53.87 µW** | ×1.12–1.93 | [E] + [A] |
| Total power, one decision every 40 ms | 50.28 µW | 81.99–207.70 µW | 83.43–214.06 µW | ×1.66–4.26 | [E] + [A] |
| Total power, HopCIM-AP domains-only, at U | 13.63 µW | 16.84–38.45 µW | 17.08–39.54 µW | ×1.25–2.90 | [E] + [A] |
| Area | 28-nm estimate in `ENERGY_ESTIMATE.md` | not estimated | not estimated: no flash macro area is available | — | — |

**How to read the energy rows.**
- The flash saves what the original spends to keep its weight cells powered (2.77 µW of leakage) and the SRAM tile
  reads it replaces (0.35 µW at U).
- It adds the energy of reading every tile from the flash on every pass: 80,032 page reads of 266 bits per
  inference, plus the front-end's reads every hop. Version 2 senses 4 % more bits than version 1 (the ECC bits).
- At the low end of the [A] band (0.068 pJ per sensed bit) version 2 needs 12 % more power at U than the original;
  at the high end (0.30 pJ) 93 % more. Both ends come from `docs/gap/norflash/digital_bounds.py`, not from a
  measured macro.

## 4. Deviations from the frozen plan

Each is reported here, as `NOR2_GATES.md` requires. None changes an expected value, a vector, a golden output or a
check of the original's benches.

1. **`nor_pim_array` is in `rtl/nor_flash.sv`, not in a new file `rtl/nor_pim_array.sv`** (§2 of the gates).
   Every file list (simulation scripts, proof scripts, `hopcim.core`, the synthesis scripts, the X-HEEP core file)
   already names `nor_flash.sv`; one file keeps all of them valid. The module is the same.
2. **The depthwise store's read time has its own parameter** (`NOR_DWS_READ_NS`, default 200 ns). The gates say the
   store stays at L = 1 in the sensitivity runs; with one shared read time, the 15.36-MHz case would have given the
   store L = 4, which the elaboration check rejects. The store is the same model with the same defaults.
3. **The write's cycles are spent in a slightly different order than §2 describes.**
   - The gates list: read the page (L), merge, program (P), read back (L), compare (1 cycle): 2L + P + 2.
   - The first draft requested the read-back in the cycle in which the write lands. On an FPGA block RAM a read of
     the address being written in that cycle may return the old word, which would make good writes look failed.
   - The RTL requests the read-back one cycle later and compares as the word arrives, with no separate compare
     cycle. The total is the same, 2L + P + 2, and V2 measured it for every write (13, 15, 17, 41).
   - A program loop after a failed verify adds L + P + 1 cycles (V2 (e): 24 and 46 cycles for 2 and 4 loops).
4. **Added beyond the plan, for checking only.**
   - Simulation-only counters in the flash: the reads of the fault's page and how many of them the fault changed
     (so V9 can compare CE and UE with the changed reads), and the cycles the flash was busy programming (for the
     sensitivity table).
   - `tb/nor_count.sv`: counts engine passes and store reads, for V9 (i).
   - A simulation assertion in the engine that every page taken has the address {tile, row group} the pass needs
     (V8 asks for it; it is in the engine, not the bench).
   - All are `ifdef VERILATOR` or bench files; the synthesized design does not contain them.
5. **Formal harnesses: what changed** (V7 allows the first three kinds).
   - Helper assertions that the arrays' write state is idle: `n_arr` (engine) in `gseq_formal.sv`,
     `gseq_formal_all.sv`, `seq_formal.sv`, `seq_pair.sv`, and `n_arrd` (store) in the last two. They are proved
     like every other assertion; no assumption was added.
   - The write inputs stay tied low, as in version 1.
   - The store probe decodes the stored 72-bit word with `nor_secded_dec` (`seq_formal.sv`, `seq_bind.sv`).
   - Not in V7's list: the simulation-only fills (`-DSIM`) of version 1's deviation 15 now write random 266-bit
     and 72-bit words, the new page widths. They exist so that the simulation, like the proofs, runs with
     arbitrary weights; their effect is the different Q6 cycle numbers and run count in §2.
6. **Logs renamed.** Version 2's gate logs are `sim/logs/nor2_*`, so version 1's `nor_*` logs stay as they were.
   `sim/logs/regression.log` and the bench logs it writes are the regression's own and were rewritten by V3 on
   the final RTL.
7. **Two bugs in my own V9 script, fixed before the final run.**
   - The first V9 run printed "V9: FAIL". Both causes were in the evaluation, not in the design.
     - The flash prints an extra first line in runs with an injected fault ("nor_flash 0: fault mode …"), and the
       script took that line as the counter line. Every CE and UE then read as empty.
     - The ECC-off control picked "the stuck value that changes the bit" from its own runs. Without ECC, the
       controller writes the stuck value back into the page when it merges a word, so the stored bit then equals
       the stuck value and its changed-read count is 0. The script then expected the wrong one of the two runs to
       fail. The value is now taken from the ECC-on runs (stuck-at-0 changes 12,625 reads, stuck-at-1 none).
   - The raw outputs of the first run already met every criterion. The whole V9 was run again from the start with
     the fixed script, and §2 reports that second run (`sim/logs/nor2_system.log`).
8. **V2 and V8 run again on the final RTL.** The first run (`nor2_unit.log`, 12:14) was older than the last edit
   of `nor_flash.sv` (12:17, simulation-only counters). Both were run again afterwards with the same result; §2
   reports the second run.
9. **The block-RAM prediction was missed, in the cheaper direction.** V11 predicted 83.5 ± 1 tiles; the bitstream
   uses 81.5 (74 RAMB36 + 15 RAMB18; the original 77 + 13).
   - The engine's flash takes 30 tiles instead of 32. Each array of 1,024 pages × 266 bits maps to 7 RAMB36 and
     1 RAMB18 (270 bits wide), 7.5 tiles (out-of-context synthesis, `nor_work/ooc_nor2_d4`). The original uses
     its 32 RAMB36 32 bits wide and leaves their 4 parity bits per word empty; the ECC bits fill them.
   - The depthwise store moves from 2 RAMB18 (512 × 56) to 1 RAMB36 (512 × 72): the same one tile.
   - 77 − 4 + 1 = 74 RAMB36 and 13 + 4 − 2 = 15 RAMB18, as measured. The prediction had counted the engine's 32
     tiles unchanged. Nothing was changed to meet it.
10. **Version-1-only scripts were not updated:** `run_nor_sense.sh`, `run_nor_equiv.sh`, `run_nor_diff_control.sh`,
    `run_nor_flipdbg.sh`. They reproduce version 1's results (`NOR_RESULTS.md`) and need version 1's RTL
    (`git checkout 53cd055`). Version 2 uses `run_nor2_sense.sh`; the other three are not needed (no all-ones
    state, no model change after a build, and no unexplained flip).
11. **`sim/run_nor_networks.sh` takes its cores from `CORES=`** (default `0-3`, as before), so it could run beside
    the sweep's broken variants. The steps and checks are the same.
12. **Five hold-time failures outside the system clock** [M]. The design-wide hold slack is −0.448 ns on 5
    endpoints, all in X-HEEP's SPI-slave transmit FIFO (`gen_spi_slave.obi_spi_slave_i/u_dcfifo_tx`), on the
    crossing from the system clock to `spi_slave_clk_pin`. The original has +0.078 ns hold there; its setup on the
    same crossing already fails (−12.285 ns, version 2: −11.821 ns). The SPI slave is not used: the board is
    loaded and run over JTAG. V11's criterion is the system clock, which meets setup and hold. I did not trace why the
    crossing's hold now fails as well; it is reported, not gated.
13. **One of the original's stored SoC logs is stale.** `sim/logs/soc_hopcim_net_cim.uart.log` in the original
    comes from the baseline commit `3f60cab` (2026-11-07, "before the consistency fixes") and was never
    regenerated. The firmware entered the repository a day later (`80b83c1`, `sw/applications/hopcim_net/main.c`);
    it prints the cycle count on its first line, and the per-layer counts differ from the log's. Against the stored
    log, version 2's text differs in 16 lines, 14 of them not about loading.
    - Version 1's log has the same 14 lines. Version 1's statement that the whole UART text equals the original's
      except the loading lines (`NOR_RESULTS.md`) is therefore not true for this one app; that document stays
      unchanged (V1), and this is the correction.
    - To settle it, I built the original's SoC model from `git archive 50aff35` in its own X-HEEP tree
      (`nor_work/xheep_base`, the same pinned X-HEEP commit and patch series) and ran the app again
      (`nor_work/soc_base`, driver `nor_work/soc_base.sh`, kept as `sim/nor2_soc_base.sh`; its UART text is kept as `sim/logs/nor2_base_soc_hopcim_net_cim.uart.log`). Against that run, version 2 differs in the loading
      line only, as every other app.

## 5. Drawbacks found during implementation

Version 1's drawbacks 2 (no rewrite without erase), 7 (erased means −1), 8 (wasted cells in the store) and 9
(rewriting is very slow) are gone or reduced. The others remain, and version 2 adds some.

1. **Sensing energy dominates** [M × A]: 1.45–6.39 µJ per inference, against 1.013 µJ [E] for the whole network in
   the original. Every pass reads its tile from the flash; nothing is cached. That is the design choice (weights
   only in the flash), and the ECC bits add 4 %.
2. **A write is a read-modify-write of a 256-bit page** [M].
   - 13 cycles per 32-bit word at the defaults; 86 with slide 4's 20-µs write.
   - Each word write programs the whole page again, so a page of 8 words is programmed 8 times during loading.
     A controller that collects a page before programming it would cut this by 8; that would be a redesign of the
     load path, not made here.
   - On a chip, each page program wears the cells. With 8 programs per page per full load, the endurance budget
     (typically 10⁴–10⁵ cycles for NOR [A]) is used 8 times faster than necessary.
3. **A stuck cell makes programming report failures** [M]. With ECC, a cell stuck at the wrong value is corrected on
   every read, but every program of its page fails its verify after 4 loops (8 failures for the 8 words of the
   page in V9). Correct behaviour for a flash, but the unchanged firmware never reads the verify flag, and on the
   FPGA nothing stops.
4. **Programming blocks computation.** While a page programs, no pass can run; the endpoint holds unit starts and
   live-audio work (unchanged from version 1).
5. **Little timing margin.** At 4.096 MHz the worst hop leaves 1,900 cycles (2.3 %). Slide 4's 300-ns read (L = 2)
   already misses the deadline there; the next clock is 5.12 MHz (+25 %).
6. **ECC costs logic** [M]. The engine's flash, with four 256-bit decoders and one encoder, takes about 6,000 LUTs in
   synthesis (out-of-context, `nor_work/ooc_nor2_d4`); on a chip that is extra area and energy per read, which
   the 28-nm model does not include.
7. **ECC results are invisible to the unchanged firmware.** NOR_STATUS and the CE/UE counters exist, but the firmware
   never reads them. A real system would need firmware that reads them and, for example, reloads a page.
8. **Three or more wrong bits in a page can be miscorrected** without a flag: a property of every SECDED code.

## 6. What this work cannot show

| Level | Shown here | Not shown |
|---|---|---|
| Architecture and function | Bit-exact equivalence with the original, every intermediate value; the timing contract with a read latency L; the partner's model's read, burst and write behaviour; program-verify, ECC and retention behaviour of the *model*; the architecture's response to modelled faults | — |
| Memory macro | The interface a macro would need: page burst read, page program with verify loop, sector erase, ready, verify and ECC flags | Sense-amplifier and page-buffer design, bitline length, the charge pumps and their wake-up after power-off (it would lengthen every HopCIM-AP wake-up), read-voltage regulators |
| Physical | Nothing | Sense margins, threshold distributions, retention time, read disturb (each network row is read about 41 times per inference), endurance, temperature, energy, area, the silicon cost of ECC |

- The deck's times are the partner's design values, not measurements here.
- On the FPGA the model runs with the design point's cycle counts (L = 1, P = 9) at 15.36 MHz: a read takes 65 ns
  there, not 200 ns. The board checks function, not flash timing.
- The fault and power-off models are behavioural; they show how the design reacts, not how often faults happen.

## 7. Possible next steps

1. Firmware that reads NOR_STATUS after loading and during operation, so failed programs and uncorrectable reads
   are reported. This is a firmware change and was not made here.
2. Skip the reload at power-up when the weights are already resident. That is flash's functional gain here, and the
   unchanged firmware does not use it.
3. Collect a whole page before programming it (8 words, one program), to cut load time and wear by 8.
4. Model the macro's wake-up time in the HopCIM-AP domain wake-ups.
5. If a NOR, SONOS or embedded-flash process kit becomes available (SkyWater SKY130 lists SONOS cells), measure one
   page read and replace the [A] energy band.

## 8. Reproduction, and the board run (V12)

Work directory for copies and builds: `~/APlus_Project/nor_work`. The original's main worktree is never used.
Tools and Python packages: `env/` (`env/tools.txt`). Where every file is backed up, and what is deliberately not on
GitHub: `docs/BACKUP.md`. The bitstreams of both NOR versions are on the `artifacts` branch.
Python: `~/venvs/kwsgate/bin/python`. Verilator and Vivado: `source ~/APlus_Project/planenest/hw/xheep_env.sh`.
Keep the machine at about 12 busy cores (`taskset`); it has reset under full load.

```bash
cd ~/APlus_Project/hopcim-nor
sim/run_all.sh 4                                 # V3: the 68 benches (about 45 min)
sim/run_nor_unit.sh                              # V2 and V8: model and flash benches, engine at L = 1-4, volatile control
sim/run_nor_diff.sh                              # V4: traces against git archive 50aff35 (nor_work/baseline_50aff35)
sim/run_seq_allclips.sh d4; sim/run_seq_allclips.sh appd    # V5: 4,890 clips each (about 30 min each)
sim/run_nor_system.sh                            # V9: retention, injected faults with and without ECC, counters
sim/run_nor2_sense.sh                            # timing sensitivity, 5 cases, in copies under nor_work
sim/run_energy_counts.sh cim 5 1 d4; ~/venvs/kwsgate/bin/python model/nor2_energy.py    # V13
sim/run_nor_networks.sh                          # the other networks and their mutants (CORES=0-3 by default)
sim/nor2_mutant_compare.sh                       # V6: network mutants against the original's (sim/logs/nor_base_<x>.out)
sim/run_nor2_sweep.sh runs; sim/run_nor2_sweep.sh check       # W1-W3 (about 70 min on 3 cores)
sim/run_nor2_sweep.sh mut abcdef 0,1,2,3,7,8; sim/run_nor2_sweep.sh mutcheck   # V6, sweep mutants (about 2 h)
# V7: one proof set at a time, on cores of its own (yosys-slang and yosys-smtbmc from oss-cad-suite)
formal/prove.sh <out> <worlds> <mut> | tee sim/logs/nor2_formal_proof.log
formal/prove_count.sh <out> | tee sim/logs/nor2_formal_count.log
formal/prove_net2.sh <out>  | tee sim/logs/nor2_formal_net2.log
formal/prove_seq.sh <out>   | tee sim/logs/nor2_formal_seq.log     # after V3: Q7 compares with the bench logs
sim/nor_formal_compare.sh                        # verdict lines against the original's sim/logs/formal_<x>.log
# V10 and V11: the X-HEEP tree of this worktree (hw/ip/hopcim -> this worktree), then the SoC models and the bitstream
xheep/setup.sh ~/APlus_Project/nor_work/xheep_nor
OUT=~/APlus_Project/nor_work/soc xheep/build.sh ~/APlus_Project/nor_work/xheep_nor sim-s   # and sim, sim-ded
sim/run_nor_soc.sh cim_s cim_smoke hopcim_seq hopcim_stream    # and the cim and ded runs of §2
sim/nor2_soc_models.sh                           # V10 in one go: the three models, then all 15 runs
sim/nor2_soc_base.sh hopcim_net                  # V10, deviation 13: the original's SoC model and a fresh hopcim_net reference
OUT=~/APlus_Project/nor_work/bitstreams_nor2 xheep/build.sh ~/APlus_Project/nor_work/xheep_nor dwu
sim/nor_fingerprint.sh                           # V1: the main worktree is unchanged
```

**V12, the board.** The same commands as version 1's N11, with the version-2 bitstream (run by the student on
2026-12-27; results in §2):

```bash
cd ~/APlus_Project/planenest/hw
NOR2=~/APlus_Project/nor_work/bitstreams_nor2/xheep_nexys_bscan_cim128kdwu.bit
./board_run.sh hopcim_seq_dwu_nexys.elf $NOR2 120     # expected: 60 of 60 exact, 67,856 cycles each
TAG=_dwu ./board_khop.sh 42 $NOR2                     # expected: no overrun at k = 1, 2, 4; recordings = golden model
```

The one-time setup line differs from both the original (314,968) and version 1 (529,347): it was 346,063. It is
reported, not gated; I did not trace why the board's increase (×1.10) is smaller than the SoC model's (×1.18).

- The microphone runs heard a different room from the original's, so their sample statistics differ. The live runs
  reported keywords this time (2, 8 and 8 at k = 1, 2, 4); they are not scored. As on the original, every recorded
  decision was `_unknown_`, so the recording check covers that class only.
- The microphone and live logs stay in `planenest/hw/` (`khop_board_20261227_193806.log` and the files it lists)
  and are not committed. Only the sequencer log is (`sim/logs/nor2_board_seq_dwu.uart.log`).

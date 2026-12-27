# Digital NOR-flash HopCIM: results

Branch `hopcim-digital-nor-cim`, forked from `50aff35`, the original HopCIM.
- **Plan:** fixed before any RTL in `NOR_GATES.md`, commit `ef8f477`, frozen with `NOR_GATES.sha256`.
- **Design:** `NOR_DESIGN.md`. **Baseline record:** `BASELINE.md`.

Labels:
- [M]: measured, by RTL simulation, the SoC model, synthesis or the board.
- [E]: HopCIM's 28-nm energy model, about ×2 uncertain.
- [A]: an analytical estimate with the assumptions stated.
- [P]: a value printed in Hu et al., *Micromachines* 14 (2023) 1175.

**No physical flash behaviour was measured.** The FPGA's block RAM stands in for the flash array. Every flash energy
figure is [A], and so is every flash time; the reliability tests check how the *architecture* reacts to modelled
faults, not how often a real cell fails.

## 1. Gates

**Summary:** 10 of the 12 gates pass, the board (N11) included. N3 fails as written, and the cause is known: unprogrammed
flash reads as all ones (deviation 2). N8 fails one of its criteria, a fault that zero inputs hide (below). No criterion
was changed.

| Gate | Result | Verdict |
|---|---|---|
| **N1 Baseline** | `BASELINE.md` and `baseline_fingerprint.txt` recorded at `ef8f477`. At the end (2026-12-27, after every other run) the main worktree's fingerprint is identical to the one taken at the start, all 90 lines: HEAD `50aff35`, git status, every tracked file's id, the hashes of the modified and untracked files, and the 25 bitstreams in `planenest/hw/bitstreams` (`sim/nor_fingerprint.sh`, `sim/logs/nor_fingerprint.txt`) | **pass** |
| **N2 Regression** | 68 of 68 entries of `sim/run_all.sh` pass on the final RTL, with default parameters (`sim/logs/nor_regression.log`). The expected-fail entry (`!run_mic_tb.sh cim 4 1`: R6b overruns at 4.096 MHz) still fails, as it must, and so counts as a pass, exactly as in the original's log | **pass** |
| **N3 Differential** | Stream (D4), microphone (D4) and ResNet8: **identical traces**. Every engine pass (268,231 / 263,241 / 615,428 passes with their 16 results), every DWU result (505,000 / 505,000 / –), every class and logit; 1,041,659 / 1,031,632 / 1,230,856 lines. Sequencer (D4): 96 of 110,137 results differ, all on front-end tiles 0 and 1 that the bench never loads and never checks; every other line is identical, and so are the bench's own results (0 errors, 67,789 cycles in both). The baseline with all-ones block RAMs gives a trace identical to the branch's (deviation 2) | **fail as written; explained by the erased state of unprogrammed flash** (3 of 4 benches identical; the 4th identical against the all-ones control) |
| **N4 All clips** | `d4`: 4,890 clips, 0 logit or class errors, 67,789 cycles each. `appd`: the same. Engine senses 97,839,120 = 4,890 × 20,008 (`d4`) | **pass** |
| **N5 Mutation** | Every mutant gets the same verdict as on the original. Network mutants, against the original's scripts run at `50aff35` (deviation 12): ARM DNN-S 5, ARM CNN-S 7, anomaly detection 6, ResNet8 7, all with identical verdict lines, error counts included (`sim/logs/nor_mutant_compare.log`). HopCIM-AP: 7 of 7 caught in both; (a) and (b) report their first error 1,423,608 cycles later, which is exactly the longer weight loading. Sequencer sweep, mutants a–f (deviation 11): all six lines identical, (b) not caught by the cycle counts in both, W4 5 pass / 1 fail in both (`sim/logs/nor_sweep_mutants.log`). `tb/indep` unchanged | **pass** |
| **N6 Formal** | All four proof sets pass on the final RTL, and every verdict line is the original's (`sim/logs/nor_formal_compare.log`): `prove.sh` F1–F5 (the timing contract at 128 and 512 tiles, every broken variant caught); `prove_count.sh` C1–C6 (the cycle formula for all 1,557,284 legal dense and general layer records); `prove_net2.sh` R1–R7 (every mode; ResNet8 155,814 in the proof's harness, 0 wrong outputs, all 9 changes caught by the same check after the same number of operations); `prove_seq.sh` Q1–Q7 ("ALL PASS"; the KWS network 67,788 cycles for every input and longest run 72,505, as on the original; all 11 changes caught; both existing benches line for line equal to their logs with the checker bound). The lines that differ: the assertion counts (+2 helper assertions per model, +3 in the sequencer's, deviation 13 and 15), the label "(with nor_flash.sv)", and in Q6's random simulation the cycle in which each change is caught and the number of common runs (30 instead of 24), because the random contents differ (deviation 15). Three solvers (bitwuzla, yices, z3), at 128 and 512 tiles, as on the original | **pass**, with deviations 3, 13, 14 and 15 |
| **N7 Flash, unit** | 31 of 31 model checks: (a) program only clears bits; (b) a 0 cannot be programmed back to 1, the sticky error and the failure count; (c) erase then program is exact; (d) weak cells needing 2 and 4 pulses pass with that many pulses counted, one needing 5 fails after 4. The volatile control fails its retention check, as it must. Engine bench with `SENSE_CYC` = 1, 2, 3, 4: 3,001 passes each, 0 value mismatches, 0 done-timing errors, 0 issue-interval errors (1,748–1,775 back-to-back starts), exactly 8 senses per pass | **pass** (run again on the final RTL: identical log) |
| **N8 Flash, system** | (g) The three power-domain benches pass with each flash array powered off 9 to 191 times; all three fail (113 errors in the first) with `NOR_VOLATILE`. (h) A flip on every sense of a used conv1 word: FAIL, as required. The same in an unused tile: PASS, as required. A flip on every sense of a used DW-store word: FAIL, as required. A stuck cell: exactly the value that differs from the programmed bit fails (101 errors), as required. **A flip on one sense only of the used conv1 word: PASS, where FAIL was required.** (i) Engine senses = 8 × passes (2,105,928 = 8 × 263,241); DW store senses = the original's store reads (37,269); 20,008 network senses per inference, as predicted | **fail on one criterion of (h)**; root cause below |
| **N9 SoC** | 15 of 15 app runs give the original's PASS line: small SoC (S) 3, R6b 8, dedicated front-end 4. The whole UART text is identical except the lines that time weight loading (§2) | **pass** |
| **N10 FPGA** | The D4 live-audio bitstream (`dwu`) builds in a separate X-HEEP tree (`~/APlus_Project/nor_work/xheep_nor`), sha256 `558675a8c029b61d…`. LUTs 44,463 (+1.0 %), flip-flops 41,535 (+0.9 %), block-RAM tiles 83.5 (the same), DSPs 148 (the same). The 15.36-MHz system clock meets timing: worst slack +15.776 ns (original +16.18 ns), hold +0.229 ns (the same). The design-wide worst slack is −12.198 ns on 64 endpoints, all on the unused SPI-slave crossing; the original has the same 64 (−12.285 ns). Second build, after the fix of deviation 9 | **pass** |
| **N11 Board** | Run by the student on 2026-12-27 with the flash bitstream (all 7 programming logs name it) and the original's D4 firmware. 60 sequencer runs: 0 wrong logits or classes, classes 20 of 20 = golden = label, go→IRQ 67,856 cycles in all 60, CPU-active 9,669–9,671 (whole window) and 451 (streaming step). The UART log is line for line the original's board log (2026-11-23) except the one-time setup, 529,347 cycles against 314,968. Live path at k = 1, 2, 4: 500 / 250 / 125 decisions per 10 s, overrun 0. Real microphone: 25 of 25, 13 of 13, 7 of 7 decisions equal to the golden model (all `_unknown_`, as on the original) | **pass** |
| **N12 Energy** | 94 of 96 activity counters equal the original's; the two that differ count idle cycles during the longer weight loading (+1,423,608 each). Sensing per inference [M] × [A]: 1.39–6.15 µJ, as predicted. Power: §2 | **pass** (as a report) |

**The single-sense flip (N8 h): root cause.** `sim/run_nor_flipdbg.sh` binds a monitor into a copy of the bench
and prints the input that meets the flipped weight bit (`sim/logs/nor_flipdbg.log`).
- The one flipped sense belongs to tile 8, row group 0, and its input in row 0 is **0**. The error is multiplied
  by zero and leaves every result unchanged: the bench's trace is identical to the fault-free one.
- 22 of the first 40 senses of that word meet a zero input. With all 40 flipped, the bench fails (1 error).
- This is a property of the network, not a defect of the model or the bench. Zero inputs (padding, ReLU zeros)
  mask a transient weight error on the sense that meets them.
- The frozen criterion is reported as failed. It was not changed.

**Timing sensitivity** (reported, not gated; `sim/logs/nor_sense.log`) [M]:

| `SENSE_CYC` C | Network cycles (20 clips, all exact) | Worst hop, live audio (150 hops) | Lowest clock: worst hop / 20 ms | At 4.096 MHz (81,920 cycles per hop) | At 5.12 MHz |
|---|---|---|---|---|---|
| 1 (default; 1,024 sense amplifiers) | 67,789 | 80,020 | 4.00 MHz | **meets** the deadline, 1,900 cycles to spare; 101 of 101 decisions exact | meets |
| 2 | 70,290 | 82,671 | 4.13 MHz | **overruns**: 76 overruns, 75 of 101 decisions wrong | meets, 101 exact |
| 3 (Hu et al.'s 128 SAs at 10.9 ns) | 72,791 | 85,322 | 4.27 MHz | **overruns**: 76 overruns, 75 wrong | meets, 101 exact |
| 7 (128 SAs at 26 ns) | 82,795 | 95,926 | 4.80 MHz | **overruns**: 101 overruns, 100 wrong | meets, 101 exact |

Network cycles grow by exactly 2,501 × (C − 1), one cycle per engine pass. The results stay bit-exact for every C;
only the deadline is lost.

**The other networks on the flash engine** [M] (`sim/run_nor_networks.sh`, `sim/logs/nor_networks.log`). Each runs the
original's RTL bench and checks, unchanged:

| Network | Inputs | Result | Cycles per inference | Original |
|---|---|---|---|---|
| ARM DNN-S | 4,890 test clips + 2,000 stress inputs | logits SHA-256 = TensorFlow Lite Micro's (`cc41dce4…`, `77be1c71…`) | 990, every input | the same |
| ARM CNN-S | 4,890 + 2,000 | = TensorFlow Lite Micro's (`618c0880…`, `c92377d4…`) | 46,002 | the same |
| Anomaly detection (ToyCar) | 48,608 real + 2,000 stress windows | output SHA-256 = the frozen value (`a7d3086c…`, `25b61cd9…`) | 2,756 | the same |
| ResNet8 | 10,000 CIFAR-10 test images | 0 wrong logits, classes or lost results | 155,814 | the same |
| Three networks on one bench (BT1); the CNN-S benches (G5 a) | — | pass | — | pass |

**The layer-shape sweep (the original's W1–W3) on the flash engine** [M] (`sim/logs/nor_sweep.log`). The 12 test
worlds of the original's sweep gate, 26,450 runs of every legal dense and general layer shape, on the copy of the
bench described in deviation 11:
- every output byte is right (10,260 programs and 13,225 runs per data set, 0 wrong, 0 hung, 0 runs without exactly one done,
  0 starts while the engine was not ready, 0 rewrite hazards);
- every cycle count equals the original's prediction, and all 12 cycle files are **byte-identical** to the
  original's (`planenest/hw/jobs_net5/sweep/out`);
- the price is simulation time: the two `programs` worlds took 120 and 132 minutes, against about 18 minutes for
  all 12 worlds on the original. Each of their 400 programs clears and restores about 340 tiles, which on flash
  is 61.6 million program pulses and 135,974 tile erases per world (drawback 9).

## 2. Comparison with the original HopCIM

Both versions run the default design, D4: baseline S with the digital depthwise unit on every depthwise layer.
Both use the same weights, vectors, golden outputs, benches and checks. The flash column uses the default
`SENSE_CYC` = 1, unless a row says otherwise.

| Metric | Original HopCIM (`50aff35`) | Digital NOR-flash HopCIM | Difference | Evidence |
|---|---|---|---|---|
| Classification accuracy, 4,890 GSC test clips | 91.80 % (reference accuracy, unverified) | 91.80 %: every logit of every clip is identical | 0 | [M] logits (N4); accuracy from `ABLATION_RESULTS.md` |
| Bit-exact against TFLite int8 | 4,890 of 4,890 clips, every logit and class | 4,890 of 4,890 | none | [M] N4, N3 |
| Intermediate values against the original | — | Every engine pass result, DWU result, logit and class identical on 3 benches (2.4 M passes); the 4th identical except unchecked passes on unloaded tiles | — | [M] N3 |
| Verification passed | 68 of 68 regression benches; 4 proof sets; mutant runs; 4,890 clips; SoC apps; board | The same: 68 of 68; all 4 proof sets with every verdict the original's; every mutant the same verdict; 4,890 clips exact (twice); 15 of 15 SoC runs; on the board, the 60 runs and the microphone checks as on the original. Plus the flash's own tests: N7 pass, N8 one criterion failed (§1) | identical verdicts; one added flash criterion fails | [M] §1 |
| Inference cycles (network, go → interrupt) | 67,789 | 67,789; with a slower sense: 70,290 / 72,791 / 82,795 (C = 2 / 3 / 7) | 0; +2,501 × (C − 1) | [M] |
| Longest possible network run (proof over every input) | 72,505 | 72,505 (C = 1) | 0 | proof (N6, Q4) |
| Worst hop, live audio, 150 hops | 80,020 cycles | 80,020; 82,671 / 85,322 / 95,926 (C = 2 / 3 / 7) | 0; +2,651 × (C − 1) | [M] hop monitor |
| Lowest operating clock (worst hop / 20 ms) | 4.00 MHz, run at 4.096 MHz | 4.00 MHz; 4.13 / 4.27 / 4.80 MHz (C = 2 / 3 / 7), so the next PDM-divider clock is 5.12 MHz | 0; +25 % clock for C ≥ 2 | [M] |
| 20-ms deadline at 4.096 MHz | met, 1,900 cycles to spare | met, the same; missed for every C ≥ 2 (75–100 of 101 decisions wrong) | 0 at C = 1 | [M] |
| CPU-active cycles | Per decision 9,677–9,679 (whole window), 459 (streaming step); front-end 4,743 per frame (mean) | Identical, line by line | 0 | [M] SoC UART |
| Weight loading, once at power-up | D4 on the board: 314,968 cycles. Design S in the SoC model: one tile 2,309, setup 443,532 | D4 on the board: 529,347. S: 11,768 and 1,019,067 (front-end, 8 tiles: 20,555 → 94,191) | D4 ×1.68 (+214,379); S ×5.1 per tile, +575,535 | [M] board (N11) and SoC UART (N9); `PROG_CYC` = 41 [A] |
| FPGA LUTs / FFs / BRAM tiles / DSPs (D4 live-audio bitstream) | 44,022 / 41,178 / 83.5 / 148 | 44,463 / 41,535 / 83.5 / 148 | +441 (+1.0 %) / +357 (+0.9 %) / 0 / 0 | [M] Vivado 2024.1 |
| System clock slack (15.36 MHz) | +16.18 ns | +15.776 ns | −0.40 ns, still met | [M] |
| Weight memory | Engine: 128 tiles × 8,192 bits (128 KiB SRAM-style array, block RAM on the FPGA); DW store 512 × 56 bits | Engine: the same 1,048,576 cells, flash; DW store 512 × 64 cells (8 per word unused); plus a one-word program buffer and two program-verify controllers | +4,096 cells in the DW store | design |
| Volatility | Weights lost at power-off; reloaded at every power-up; HopCIM-AP keeps the weight array powered | Weights kept with no supply (behavioural model; retention [A]) | — | [M] N8 (g), behavioural |
| Sensing energy per inference | Weight reads are part of the macro: tile select 91.3 nJ, store reads 0.8 nJ | 1,395–6,154 nJ | +1,303 to +6,061 nJ | [E]; [A] |
| Dynamic energy per inference (network) | 1,013 nJ | 2,316–7,075 nJ | ×2.29–6.98 | [E] + [A] |
| Leakage (standby) power, D4 | 20.52 µW | 17.75 µW: the weight and store cells (2.77 µW) need no supply. The flash periphery's standby is not modelled | −2.77 µW | [E]; [A] |
| Total power at U (one decision every 320 ms) | 27.96 µW | 31.17–52.78 µW | ×1.11–1.89 | [E] + [A] |
| Total power, one decision every 40 ms | 50.28 µW | 81.99–207.70 µW | ×1.63–4.13 | [E] + [A] |
| Total power, HopCIM-AP domains-only, at U | 13.63 µW | 16.84–38.45 µW | ×1.24–2.82 | [E] + [A] |
| Area | 28-nm estimate in `ENERGY_ESTIMATE.md` | Not estimated: no flash macro area is available | — | — |

**How to read the energy rows.**
- The flash saves exactly what the original spends to keep its weight cells powered: 2.77 µW of leakage, and the
  SRAM tile reads it replaces (0.35 µW at U).
- It adds the energy of re-sensing every tile on every pass: 20,008 senses of 1,024 bits per inference, plus 567
  per hop for the front-end.
- At the low end of the [A] band (0.068 pJ per sensed bit) the flash version needs 11 % more power at U. At the
  high end (0.30 pJ) it needs 89 % more.
- Both bands come from `docs/gap/norflash/digital_bounds.py`, not from a measured macro.

**N11: the board** [M] (run by the student on 2026-12-27).
- The firmware is the original's D4 firmware, unchanged. The bitstream is the flash build,
  `~/APlus_Project/nor_work/bitstreams_nor/xheep_nexys_bscan_cim128kdwu.bit`, sha256 `558675a8c029b61d…`; the
  programming log of every one of the 7 runs names that file. It is not in `planenest/hw/bitstreams/`, which N1
  fingerprints.
- Each run reprograms the FPGA, so the flash arrays start erased, as the unchanged firmware needs.

```bash
cd ~/APlus_Project/planenest/hw
NOR=~/APlus_Project/nor_work/bitstreams_nor/xheep_nexys_bscan_cim128kdwu.bit
./board_run.sh hopcim_seq_dwu_nexys.elf $NOR 120      # 60 sequencer runs
TAG=_dwu ./board_khop.sh 42 $NOR                      # live path and microphone recordings at k = 1, 2, 4
```

| Check | Original, its own bitstream (2026-11-23, `DWU_RESULTS.md` R6) | Flash bitstream (2026-12-27) |
|---|---|---|
| 60 sequencer runs (20 clips, 3 ways) | 60 exact; classes 20 of 20 = golden = label | the same |
| go→IRQ cycles | 67,856 in all 60 | 67,856 in all 60 |
| CPU-active per decision | 9,669–9,671 (whole window), 451 (streaming step) | the same |
| One-time setup (61 tiles, 640 parameter entries) | 314,968 cycles | **529,347 cycles** (×1.68) |
| Live path, k = 1, 2, 4 | 500 / 250 / 125 decisions per 10 s, overrun 0; CPU-active 264 / 266 / 267 | the same |
| Real microphone, k = 1, 2, 4 | 25 of 25, 13 of 13, 7 of 7 decisions = golden model | the same |

- The sequencer log (`sim/logs/nor_board_seq_dwu.uart.log`) differs from the original's board log in one line only, the
  setup count. Every logit, class and cycle count of the 60 runs is the same.
- The microphone runs heard a different room, so their sample statistics differ; the original's k = 2 live run
  reported one keyword that this run did not. Neither is scored, and as on the original every recorded decision was
  `_unknown_`, so the microphone check covers that class only. Those logs stay in `planenest/hw/`
  (`khop_board_20261227_103737.log` and the files it lists) and are not committed.

## 3. Deviations from the frozen plan

Each is reported here, as `NOR_GATES.md` requires; none changes an expected value, a vector or a check.

1. **Bench load protocol (4 benches).** `tb_cim_seq`, `tb_cim_ap`, `tb_cim_mic` and `tb_cim_stream` overwrite the
   depthwise tiles with random data, to prove that the depthwise unit never reads them.
   - Flash cannot overwrite, because a program pulse only clears bits. The first attempt therefore stopped with
     "program of word 96 failed its verify".
   - One NOR_CTRL erase write was added before each such tile. The gates (§3.5) listed only the engine bench's
     wait for ready.
2. **N3 as written fails on one bench** (§1).
   - The original reads an unwritten block RAM as 0. The flash reads an unprogrammed tile as erased, all ones:
     every weight is −1.
   - The sequencer bench's interplay test runs front-end passes on tiles 0 and 1 without ever loading them, and
     does not check those results. 96 of its 110,137 results therefore differ.
   - Control run: the baseline with its weight block RAMs initialised to all ones gives a trace identical to the
     branch's, 440,330 lines, sha256 `01e64274179af3e1…` (`sim/run_nor_diff_control.sh`).
3. **Formal harnesses: programming tied off, a stronger assumption than §3.6.**
   - §3.6 allowed "no weight write and no erase while a run is in progress". The harnesses tie the weight-write
     and erase inputs low for the whole proof.
   - Under `NOR_FORMAL` the arrays start with arbitrary contents, which stand for weights already resident. The
     proofs therefore still cover every weight value.
   - They do not cover programming between runs; the N7 bench covers the program and erase timing instead.
   - In the original harnesses `w_we` was a free input, because writes did not affect timing there.
4. **`run_net4_tb.sh` guard.** It refuses to run unless `rtl/` equals `704882a`, the RTL of the fourth network's
   gate. `sim/run_nor_networks.sh` runs a temporary copy without that one line. Every check of the bench is kept.
5. **The "power" input of §3.2 is not a port.**
   - Power-off and power-on are simulation events, applied by the HopCIM-AP power-down simulation (`PD_SIM`).
   - The cells keep their data. The address registers are not scrambled: every sense loads its address before
     the data is used, so scrambling them could not be observed.
   - A real macro would need a power-good input and a wake-up time; neither is modelled (§5).
6. **The engine flash's counters sit in the CIM power domain.** In `appd` runs they are reset each time the
   domain is switched off, so they read 0 at the end. The DW store's counters are not affected; the `d4` runs
   give the engine counts.
7. **N12 reference value.** The gates quote 13.58 µW for HopCIM-AP domains-only (`hopcim_ap_predict.log`). The
   AP energy model's domains-only figure, which `model/nor_energy.py` uses, is 13.63 µW. The ratios are given
   against 13.63.
8. **Other script fixes, needed to run the existing tests.**
   - `nor_flash.sv` was added to five file lists that the first pass missed (`run_net4_tb.sh`, `run_net5_tb.sh`,
     `run_ad_tb.sh`, `run_ad_bt1.sh`, `run_net5_g5a.sh`).
   - `run_nor_networks.sh` sources the Verilator setup; without it the Python mutant scripts could not start.
   - `-I tb` was added to `run_energy_counts.sh`. This is a bug from before the branch: the original script does
     not build.
   - `XH=` was added to `run_soc.sh`.
9. **A fix to the flash model after the first FPGA build** (N10).
   - The first `dwu` build could not fit: the flash arrays were mapped to LUT-RAM instead of block RAM (synthesis:
     14.5 block-RAM tiles and 84,878 LUTs, 134 % of the device). I stopped the build before implementation.
   - Root cause: the model wrote each array from two separate statements (program and erase). Vivado maps such a
     memory to LUT-RAM, even though both use one address.
   - Found by synthesising the model alone in variants (`~/APlus_Project/nor_work/ramexp`):
     - the two-statement form gives 512 LUT-RAM cells and no block RAM;
     - one write statement with a data select gives 2 block RAMs (NSUB 2), or 32 (NSUB 32, the engine);
     - a per-sub-array copy of the read-address register, tried first, made no difference and was reverted.
   - The fix is one write statement. Program and erase never write in the same cycle, so behaviour is unchanged.
   - `sim/run_nor_equiv.sh` proves the model at `8bb7991` and the fixed one equivalent in yosys: 288 of 288
     equivalence points, synthesis view, small instance; the change does not depend on the sizes.
   - Results run before the fix therefore hold for the final RTL. In fact every gate except N9 was run (again) on
     the final RTL (`nor_flash.sv` last changed 2026-12-27 02:00; every log named in §1 is later): N2, N3, N4, N5,
     N6, N7, N8, N10, N12, the sensitivity runs, the other networks and the sweep. N9's SoC models (`nor_soc.log`,
     01:36) and the root-cause run of N8 (h) (`nor_flipdbg.log`, 01:41) are older and rest on this proof.
   - The same check corrected a false comment: the model never scrambled its address register at power-off, and
     does not need to (deviation 5).
10. **Added beyond the plan.**
   - The sense-time runs include 5.12 MHz.
   - N9 also compares the whole UART text, not only the PASS line.
   - N8 runs the NOR_VOLATILE control from a copy whose `nor_flash.sv` starts with the define. The bench scripts
     take no `+define` from outside, so this is the equivalent.
11. **The sequencer sweep and its broken variants run on a copy of the labmate's bench** (N5).
   - §3.5 says `tb/indep` is not touched and not run, but N5 lists `run_sweep_mutants.py`, which runs
     `tb/indep/tb_gseq_x.sv`. The two cannot both hold.
   - Run unchanged, that bench stops at its first weight write ("program request while busy"). It writes one word
     per cycle, and it restores cleared weight rows by writing over them; flash can do neither.
   - `tb/nor_gseq_x.sv` is a copy with only the weight loading changed, as §3.5 allowed for the engine bench: each
     word waits for `w_rdy`, a tile is erased before its stored rows are written back, and a run starts only after
     the last program has ended. Every run, cycle count and comparison is the original's.
   - `sim/run_gseq_x.sh` takes the bench from `TB=` (default: the kit's own); `run_sweep_mutants.py` passes it on.
   - `tb/indep` was only read. Its sha256 hashes are the same before and after (`sim/logs/nor_sweep.log`).
12. **Three stale anchors in the original's mutant scripts** (N5).
   - `run_net2_mutants.py` (N7c, N7d) and `run_ad_mutants.py` (c) look for source lines of `cim_gseq.sv` that
     commit `50150a7` rewrote: `g_oy` became `5'(g_oy)`, and `4'd0` became `RW'(0)`. The scripts therefore stop
     with an assertion on the original too. `cim_gseq.sv` is identical on both versions.
   - Each anchor was updated to the current line; the mutation itself (stride 1; accumulate flag 0) is the same.
     The same edit was made in the baseline copy of `50aff35`.
   - The original's stored logs of these two runs are older than `50150a7`. For a comparison at the same commit,
     `sim/run_nor_base_mutants.sh` runs all five network mutant scripts on that copy (`sim/logs/nor_base_mutants.log`).
13. **Two helper assertions added to each proof harness** (N6).
   - The first run of `prove.sh` on the branch failed F1 and F2: the induction step found a counterexample on
     `n_iss` in one second. The trace starts with the engine's new sense-wait register `swait` = 1.
   - With the default one-cycle sense (C = 1) `swait` is a 1-bit register that reset clears and nothing ever sets.
     It is 0 in every reachable state, but no helper statement said so, and induction starts from any state that
     satisfies the helper statements. The same holds for the flash's program/erase state `st`, which stays idle
     because the harnesses never program or erase (deviation 3).
   - `n_swait` (`swait` = 0) and `n_nor` (`st` = idle) were added to the helper statements of
     `gseq_formal.sv`, `gseq_formal_all.sv`, `seq_formal.sv` and `seq_pair.sv`. They are assertions, proved
     like every other one; no assumption was added (4 `$assume` cells, as in the original). The contract model
     has 1,028 assertions instead of 1,026.
   - The theorems are unchanged. The first run's log was overwritten by the rerun; its failing lines were
     "Temporal induction failed! / Assert failed in gseq_formal: n_iss" (F1, 512 and 128 tiles) and "1026
     assertions in the model; FAIL" (F2). Every proof in §1 is from the run after the fix.
14. **R6's simulation loads the real weights again** (N6).
   - R6 simulates ResNet8's real program inside the proof harness (`formal/tb_all.sv` around
     `gseq_formal_all.sv`). With the harness's weight write tied low (deviation 3), no weight reached the flash:
     the first run gave the right cycle count and no failed assertion, but all 11 outputs of every image wrong
     (10 logits and the class), and R6 printed FAIL.
   - Fix: in the simulation build only (`-DSIM`), the harness passes the weight write through, and `tb_all.sv`
     waits for `w_rdy_o` before each word, as the engine bench does. The proofs (no `SIM`) still tie it low.
   - In that simulation `n_nor` (deviation 13) is checked as "the flash is idle whenever a run is in progress",
     because the weights are programmed before the run; in the proofs it stays "always idle".
   - After the fix R6 gives the original's output line for line: 0 wrong outputs, every change caught by the
     same check after the same number of operations, PASS. The whole R1–R7 set was then run again.
15. **The sequencer proof's harness, adapted to the flash store** (N6).
   - The first run of `prove_seq.sh` on the branch stopped before any proof: the harness macro `SEQ_SIGNALS`
     (and `seq_bind.sv`, used by Q7) read the depthwise store's old SRAM arrays `g_dwu.st_hi`/`st_lo`, which the
     branch replaced with the flash. The probe now reads the same 56-bit word from the flash's two sub-arrays.
   - The harness fed the store write (`dws_we`) freely, in every cycle without a run and, in simulation with
     `+WRITE`, during runs. A flash program takes 46 cycles, and in the SoC the endpoint holds runs while it
     programs; a free write every cycle is not a legal input any more. As for the weights (deviation 3), the store
     write is tied low in `seq_formal.sv` and `seq_pair.sv`, and the store holds any resident contents
     (`NOR_FORMAL`). A third helper assertion, `n_dws`, states that the store's flash is idle; it is proved.
   - What this loses: the original's proofs also covered store writes between runs, and its `+WRITE` simulation
     covered writes during runs. On flash, writes during runs are blocked by the endpoint, and N7 and N8 cover
     programming; these proofs cover every store and weight content with no writes.
   - In simulation the arrays would then hold erased words, all −1. The first full run showed what that costs: Q6's
     extra change 10 ("the unit multiplies with the weights of the neighbouring tap") was not caught in
     simulation, because every tap had the same weights. Both harnesses now fill both flashes once with random
     words in the simulation build (`-DSIM`), just after their erased start: the simulation's counterpart of the
     proofs' arbitrary contents, and what the original's random writes gave. Q6 then catches all 11 changes with
     the original's checks; its lines equal the original's except the cycle numbers and one count of the random
     runs (30 common runs to their end instead of 24).
   - Q7 compares each bench's output with the bench's stored log. The first run differed only in the flash's
     summary lines, which a later simulation-only edit had extended with "; power off 0, on 0"; the stored log
     was older than that edit. It was written again by the final regression (N2) before the last run of Q7.
     Against the original's stored logs (`git diff 50aff35 -- sim/logs/seq_tb_cim_d4.log sim/logs/stream_tb_cim_d4.log`)
     the refreshed logs differ only by the two added flash summary lines, so Q7 still ties both benches to the
     original's output.

## 4. Drawbacks found during implementation

1. **Weight loading is slow** [M].
   - On the board, the default design's setup at boot (61 tiles and 640 parameter entries) takes 529,347 cycles
     instead of 314,968 (×1.68). In the SoC model of design S, one 1-KiB tile takes 11,768 cycles instead of 2,309
     (×5.1), and the setup 1,019,067 instead of 443,532. Why D4's increase is smaller was not traced.
   - These numbers use `PROG_CYC` = 41 cycles, which is 10 µs at 4.096 MHz but only 2.7 µs at the 15.36-MHz SoC
     clock. A real 10-µs pulse would take 154 cycles there, so the measured slow-down is a lower bound.
   - It happens once per power-up for the unchanged firmware. With flash it is not needed at all: the weights
     survive power-off. The firmware still reloads them only because it is unchanged.
2. **No rewrite without erase.**
   - Any change to a tile needs a whole-sector erase first: modelled 4,106 cycles; real sector erase is 1–100 ms.
   - Switching the array between networks therefore costs milliseconds, plus endurance (typically 10⁴–10⁵ cycles
     for NOR [A]). Today the board does this by reloading the bitstream.
   - Weights can no longer be swapped per inference. HopCIM never does that, but it closes that door.
3. **Programming blocks computation.**
   - While a word programs, no pass can run; the endpoint holds unit starts and live-audio work.
   - Writing weights while the audio path runs would delay hops and could overrun them. The original allowed
     weight writes between passes.
4. **Little timing margin.**
   - At 4.096 MHz the default design's worst hop is 80,020 of 81,920 cycles: 1,900 cycles, or 2.3 %, of slack.
   - A sense that takes more than one cycle per tile (C ≥ 2) adds 2,501 cycles per inference, and the 20-ms
     deadline is then missed at 4.096 MHz (§2).
   - A macro with fewer than 1,024 sense amplifiers (Hu et al. use 128) therefore needs the next clock,
     5.12 MHz (+25 %).
5. **Sensing energy dominates** [A].
   - 1.39–6.15 µJ per inference, against 1.013 µJ [E] for the whole network in the original.
   - Every pass re-senses its tile, because nothing is cached; that is the design choice (style C).
6. **A failed program is silent to the firmware.**
   - The unchanged firmware never reads NOR_STATUS.
   - On the FPGA or a chip, a word that fails its verify leaves a wrong weight and no report. Simulation stops on
     it instead.
7. **Erased means −1, not 0.** An unprogrammed tile holds −1 weights. Code that relies on unwritten weights being
   zero would compute something else. No firmware does; one bench's unchecked passes do (deviation 2).
8. **Wasted cells.** The DW store's 56-bit word is split into two 32-bit sub-arrays, so 8 cells per word stay
   erased: 4,096 cells, 12.5 % of the store.

9. **Rewriting weights is expensive, even in simulation** [M].
   - The sweep bench clears unused weight rows before each program and restores them after it. On flash, the
     restore needs a tile erase and all 256 words programmed again: about 15,900 cycles per tile, where the
     original wrote only the cleared words, one per cycle.
   - The two largest sweep worlds therefore ran for 2 hours each instead of minutes. A system that swaps weights
     often (several networks sharing the array) would pay this in time and in endurance (drawback 2).

## 5. What this work cannot show

| Level | Shown here | Not shown |
|---|---|---|
| Architecture and function | Bit-exact equivalence with the original; the timing contract with a sense time C; program, erase, verify and retention behaviour of the *model*; the architecture's response to modelled faults | — |
| Memory macro | The interface and the protocol a macro would need: sense latch, program-verify, sector erase, ready and error signals | Sense-amplifier count and timing, bitline length, sector size, charge-pump wake-up after power-off (it would lengthen every HopCIM-AP wake-up), read-voltage regulators |
| Physical | Nothing | Sense margins, threshold distributions, retention time, read disturb (at U each network row is sensed about 41 times per inference, about 10⁷ times a day), endurance, temperature, energy, area |

- Every flash energy number is [A], from `docs/gap/norflash/digital_bounds.py`. No flash area is given.
- The FPGA results measure the emulation only. Its block RAM is not flash.
- Program and erase times are parameters and were shortened (erase 1 ms, real 1–100 ms) to keep simulation
  short.

## 6. Possible next steps

1. Read NOR_STATUS after loading in the firmware, so a failed program is reported. This is a firmware change and
   was not made here.
2. Skip the reload at power-up when the weights are already resident. That is flash's one functional gain here,
   and the unchanged firmware does not use it.
3. Model the macro's wake-up time in the HopCIM-AP domain wake-ups.
4. If a NOR, SONOS or embedded-flash process kit becomes available (SkyWater SKY130 lists SONOS cells), measure
   one sense of a 1,024-bit row and replace the [A] energy band.
5. To keep the 4.096-MHz clock with fewer sense amplifiers, the sensing of the next tile would have to overlap
   the current pass. That is a redesign, and was not done.

## 7. Reproduction

Work directory for copies and builds: `~/APlus_Project/nor_work`. The original's main worktree is never used.
Python: `~/venvs/kwsgate/bin/python`. Verilator: `source ~/APlus_Project/planenest/hw/xheep_env.sh`.

```bash
cd ~/APlus_Project/hopcim-nor
sim/run_all.sh                                   # N2: the 68 benches (about 45 min on 4 cores)
sim/run_nor_unit.sh                              # N7: model and engine benches, SENSE_CYC 1-4, volatile control
sim/run_nor_diff.sh; sim/run_nor_diff_control.sh # N3: traces against git archive 50aff35, and the all-ones control
sim/run_seq_allclips.sh d4; sim/run_seq_allclips.sh appd    # N4: 4,890 clips each (~15 min)
sim/run_nor_system.sh                            # N8: retention, volatile control, injected faults
sim/run_nor_sense.sh 1 2 3 7                     # sense-time sensitivity, 4.096 and 5.12 MHz
sim/run_energy_counts.sh; ~/venvs/kwsgate/bin/python model/nor_energy.py   # N12
sim/run_nor_networks.sh                          # the other networks' benches and their mutants (4 cores)
sim/run_nor_base_mutants.sh                      # N5: the same mutant scripts on git archive 50aff35 (nor_work/baseline_50aff35)
# N5 and the sweep: the original's 12 test worlds (model/gseq_sweep.py sweep <worlds>), the bench of deviation 11
TB=$PWD/tb/nor_gseq_x.sv sim/run_gseq_x.sh <out> <worlds>/*                        # W1-W3, about 2 h for the largest world
~/venvs/kwsgate/bin/python model/gseq_sweep.py check <out>                          # then cmp <out>/*.cyc with the original's
TB=$PWD/tb/nor_gseq_x.sv ~/venvs/kwsgate/bin/python sim/run_sweep_mutants.py <worlds> <out> [letters]
# N6: one proof set at a time, on cores of its own (yosys-slang and yosys-smtbmc from oss-cad-suite)
formal/prove.sh <out> <worlds> <mut> | tee sim/logs/nor_formal_proof.log
formal/prove_count.sh <out> | tee sim/logs/nor_formal_count.log
formal/prove_net2.sh <out>  | tee sim/logs/nor_formal_net2.log
formal/prove_seq.sh <out>   | tee sim/logs/nor_formal_seq.log
sim/nor_formal_compare.sh                        # verdict lines against the original's sim/logs/formal_<x>.log
sim/run_nor_equiv.sh                             # deviation 9: the flash model at 8bb7991 = the final one (yosys)
sim/run_nor_flipdbg.sh                           # N8 (h): which input meets the flipped weight bit
# N9 and N10: an X-HEEP tree for this worktree, then the SoC models and the bitstream
xheep/setup.sh ~/APlus_Project/nor_work/xheep_nor          # hw/ip/hopcim -> this worktree
OUT=~/APlus_Project/nor_work/soc xheep/build.sh ~/APlus_Project/nor_work/xheep_nor sim-s   # and sim, sim-ded
sim/run_nor_soc.sh cim_s cim_smoke hopcim_seq hopcim_stream
OUT=~/APlus_Project/nor_work/bitstreams_nor xheep/build.sh ~/APlus_Project/nor_work/xheep_nor dwu
sim/nor_fingerprint.sh                           # N1: the main worktree is unchanged
```

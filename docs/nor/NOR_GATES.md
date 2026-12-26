# Digital NOR-flash HopCIM: design choice and gates, fixed before any RTL

Branch `hopcim-digital-nor-cim`, from `50aff35` (main, 2026-12-26). This file is frozen when committed
(`docs/nor/NOR_GATES.sha256`); results and any deviation go to `docs/nor/NOR_RESULTS.md`, never here.
Labels: [M] measured (RTL simulation, synthesis, board), [E] HopCIM's 28-nm energy model,
[A] an analytical estimate with stated assumptions, [P] a value printed in Hu et al. 2023.

## 1. Design choice

**Style C of `DIGITAL_NOR_REVIEW.md`, per-pass sensing, which is digital CIM as Hu et al. define it (Fig. 1b:
weights read out directly by sense amplifiers, multiplied and summed by digital logic beside the array).**

- The engine's weight block RAM, which stands in for HopCIM's SRAM CIM array, is replaced by a NOR-flash
  macro model, `rtl/nor_flash.sv`.
  - Every pass senses its tile from the flash array: 8 senses of 1,024 bits (8 rows × 16 int8 columns),
    straight into the existing multipliers and adder trees.
  - There is no SRAM or register copy of any tile; the flash array is the only copy of the weights.
  - Nothing is reloaded.
- The depthwise unit's 512 × 56-bit weight store becomes a second instance of the same model (56-bit senses).
  - Its weight register stays as it is: it was already the unit's operand latch, and the unit already reads
    its store during computation.
- **The modelled chip.**
  - A pass senses its 8,192-bit tile into the sense amplifiers' output latch: 1,024 sense amplifiers,
    8 senses.
  - The bit-serial periphery then computes as HopCIM's macro does.
  - The FPGA emulation streams the 8 row groups one per cycle, exactly as the original streams its block
    RAM. It reproduces the modelled cycle counts in the same way as the original.
- **Not chosen:**
  - A (input bit on the wordline) would replace the engine's datapath with AND and popcount logic over
    8,192 bits per cycle. That exceeds the FPGA's block-RAM ports and costs 9× the senses.
  - B (lookup tables, Hu's scheme) needs 6× the storage and a new multiplier.
  - D and E (reload into SRAM) are excluded by the request.

## 2. What stays exactly as it is

The MFCC front-end (`cim_fe`), the DS-CNN and its weights and parameters, the bit-serial timing contract,
the int8 × b-bit arithmetic with 48-bit exact sums, the layer sequencer (`cim_seq`, S + DWU = D4), the
depthwise unit's datapath, the window path and the live audio path, HopCIM-AP, `cim_gseq`, the address map
(only new registers are added), the firmware, the vectors and golden outputs, and every check in every
bench.

## 3. Modifications (each needed for the new memory)

1. **`rtl/nor_flash.sv` (new).** One bit per cell; erased = 1; a program pulse can only clear bits
   (cell = cell AND data).
   - Program is: read, pulse, verify read, with up to `MAX_PULSES` pulses. A failed verify sets a sticky
     error.
   - Erase works per sector and sets a sector to all ones.
   - Busy while programming or erasing.
   - Synthesizable counters: senses, program pulses, erases, verify failures.
   - Simulation only (`ifdef VERILATOR`): fault injection, the power-off model, and a volatile mode used
     only as a negative control.
2. **`cim_engine`.**
   - The weight lanes are replaced by `nor_flash`.
   - Parameter `SENSE_CYC`, the cycles needed to sense a tile; 1 by default. For C > 1 the pass waits
     C − 1 cycles before streaming: issue interval D + C − 1, done at t0 + D + C + 4. This is a single
     output latch.
   - `ready_o` is low while the flash programs or erases.
   - A weight write is accepted only when the flash is ready and no pass is in flight. New outputs give
     ready, busy, error and the counters.
   - New inputs: erase request and power.
3. **`cim_seq` (DWU).** The store becomes `nor_flash`; store writes become program operations with a ready
   signal.
4. **`cim_endpoint`.**
   - WEIGHTS and DWSTORE writes are held (no grant) while their flash is busy or a pass is in flight.
   - New registers at 0x0D0–0x0EC: NOR_CTRL (erase), NOR_STATUS, and the counters.
   - The existing registers are unchanged.
5. **Benches and harnesses.**
   - The engine bench waits for ready before each weight write.
   - Instantiations tie off the new inputs.
   - The power-off simulation adds the flash arrays to the CIM and DWU domains. They are scrambled only in
     volatile mode.
   - No expected value, vector or check is changed.
   - `tb/indep` (the labmate's kit) is not touched and not run.
6. **Formal harnesses.**
   - New ports are tied off.
   - If a proof needs it, one added assumption: no weight write and no erase while a run is in progress.
     That is the original specification's rule ("writing a tile while a pass reads it" is illegal), now
     stated for the whole run because programming blocks the array.
   - Any other change is reported as a deviation.

## 4. Behavioural parameters (assumptions, not measurements)

| Parameter | Default | Basis |
|---|---|---|
| `SENSE_CYC` | 1 | 1,024 SAs × 8 senses × 26 ns [P, Table 2, 2,048-cell bitline] = 208 ns < 244 ns at 4.096 MHz. 1 holds up to 4.8 MHz (26 ns) or 11.5 MHz (10.9 ns) [A] |
| `PROG_CYC` | 41 | ≈ 10 µs per program pulse at 4.096 MHz [A; NOR/SONOS word program is µs to tens of µs] |
| `MAX_PULSES` | 4 | Program-verify retries [A] |
| `ERASE_CYC` | 4,096 | ≈ 1 ms at 4.096 MHz [A; real sector erase takes 1–100 ms; shortened for simulation time, a parameter] |
| Sector | 1 tile (engine), the whole store (DWU) | [A] |
| Sensing energy | 0.068–0.30 pJ per sensed bit | [A] `docs/gap/norflash/digital_bounds.py` (P1) |

## 5. Gates (pass criteria fixed now)

| Gate | Pass criterion |
|---|---|
| **N1 Baseline** | `docs/nor/BASELINE.md` and `baseline_fingerprint.txt` recorded. At the end, the main worktree's fingerprint is identical (status, tracked-file ids, modified and untracked file hashes, bitstream hashes) |
| **N2 Regression** | All 68 entries of `sim/run_all.sh` pass on the branch, with default parameters. The expected-fail entry must still fail |
| **N3 Differential** | Baseline = `git archive 50aff35`, built outside both worktrees. On the sequencer, stream, microphone (D4) and ResNet8 benches: every engine pass (relative cycle, tile, width, accumulate, bank, 16 results), every DWU result, the logits and the class are identical between baseline and branch. Cycles are counted from the first engine pass after weight loading |
| **N4 All clips** | `run_seq_allclips.sh d4`: 4,890 clips, 0 logit or class errors, 67,789 cycles each (baseline log: the same). The same with `appd` |
| **N5 Mutation** | The existing mutant runs (`run_sweep_mutants.py`, `run_ap_mutants.py`, `run_net2_mutants.py`, `run_net4_mutants.py`, `run_net5_mutants.py`, `run_ad_mutants.py`) give the same killed/survived result per mutant as the baseline |
| **N6 Formal** | `prove.sh`, `prove_count.sh`, `prove_net2.sh`, `prove_seq.sh` give the same verdicts as the baseline results files, with only the changes of §3.6 |
| **N7 Flash, unit** | A macro and engine bench shows: (a) program clears bits only; (b) programming a 0 back to 1 without erase gives a verify error and a sticky flag; (c) erase then program is exact; (d) a weak cell that needs k ≤ `MAX_PULSES` pulses passes with k pulses counted, k > `MAX_PULSES` sets the error; (e) for `SENSE_CYC` 1–4 and widths 1–24, every pass meets interval D + C − 1 and done at t0 + D + C + 4, with exact results; (f) senses = 8 per pass |
| **N8 Flash, system** | (g) Retention: the HopCIM-AP power-domain benches (`run_ap_tb.sh 1 3 15 pd`, `run_ap_tb.sh 16 3 15 pd`, `run_mic_tb.sh cim 15 1 appd`), with the flash arrays in the switched domains, pass. Negative control: the same with the volatile mode must FAIL. (h) Faults: a stuck or flipped bit in a weight that is used makes the microphone bench FAIL; the same fault in an unused tile leaves it passing; a read flip on one sense of a used row FAILS it. (i) Counters on `run_mic_tb.sh cim 15 1 d4`: engine senses = 8 × engine passes, and DWU store senses = the original's store reads. Predicted per inference: 20,008 network senses (20.49 Mbit) |
| **N9 SoC** | The X-HEEP Verilator model with the branch's RTL runs the existing apps used by the original's SoC checks, with the same PASS lines |
| **N10 FPGA** | The D4 live-audio bitstream (`dwu` variant) builds in a separate X-HEEP tree. The system clock meets timing as the baseline's does. Prediction: the same block-RAM tiles (± 1), LUTs and flip-flops within +3 % |
| **N11 Board** | (Run by the student.) The baseline's board checks for `dwu` on the NOR bitstream: the same decisions, bit-exact |
| **N12 Energy** | The energy counters run on the branch. Sensing energy per inference [A] = senses × 1,024 × (0.068–0.30 pJ), predicted 1.39–6.15 µJ. Power at U, reported as [E] + [A] beside the baseline's 27.96 µW (D4) and 13.58 µW (domains-only) |

**Timing sensitivity (reported, not gated).** Measured network cycles for `SENSE_CYC` = 2, 3 and 7. These
correspond to Hu's 128-amplifier macro at 4.096 MHz with 10.9 or 26 ns per sense:
ceil(64 × T_sense × f) = 3 and 7. Also reported: whether the longest run still fits a 20-ms hop
(81,920 cycles).

## 6. What this work cannot show

- Physical NOR behaviour: sense margins, retention, read disturb, endurance, temperature, energy and area.
- The FPGA's block RAM stands in for the array. The power-off and fault models are behavioural.
- Every energy figure for the flash is [A].

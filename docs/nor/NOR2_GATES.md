# Digital NOR-flash HopCIM, version 2: the partner's PIM-array model, page ECC, and gates, fixed before any RTL

Branch `hopcim-digital-nor-cim`, from `53cd055` (version 1: `NOR_GATES.md`, `NOR_RESULTS.md`, 2026-12-27). This file is
frozen when committed (`docs/nor/NOR2_GATES.sha256`). Results and any deviation go to `docs/nor/NOR2_RESULTS.md`,
never here. Version 1's files stay as they are.

Labels:
- [M] measured, by RTL simulation, synthesis or the board.
- [E] HopCIM's 28-nm energy model.
- [A] an analytical estimate with the assumptions stated.
- [D] a value from the memory partner's NOR-flash deck (`ShareToNYCU.pptx`, slides 1–4). The deck is the partner's
  material: it is kept out of git.

## 1. Why a version 2

The student asked (2026-12-27) for two things.
- **Use the partner's behavioural model** of the NOR PIM array (deck slides 3 and 4, `mem_array_model` and
  `mem_array_model_burst`).
  - Version 1 used its own model: 32 sub-arrays of 32 bits, a 1-cycle sense, 41-cycle pulses that can only clear
    bits, erase before rewrite, and erased cells reading as 1.
- **Resolve the two failed gates of version 1**, so that the flash version is correct.
  - **N3 failed** because unprogrammed flash read as all ones (weights −1), where the original reads 0.
  - **N8 failed one criterion**: a flipped weight bit on a single read was multiplied by a zero input and went
    undetected. That is a property of the network, not of the model; no change to the model can make the outputs
    reveal it. What can be fixed is that the fault went **unnoticed**. The standard answer in flash memories is an
    error-correcting code on every page.

## 2. The partner's model, and how it is used

What the deck gives [D]:
- 256-bit page (sense/page buffer of 256 bits, 256 sense amplifiers); `DATA_W` = 256 in both Verilog models.
- Read: 200 ns (slide 1, slide 3's `#200`); `READ_LATENCY_NS` = 300 in slide 4's parameters.
- Burst read: one command, then the next page follows without a new command (slide 2); the address counter
  increments itself (slide 1). Slide 4: `BURST_MAX` = 16, `BURST_WORD_INTERVAL_NS` = 5.
- Write: 2 µs (slide 1, slide 3's `#2000`), "pgv-pgm loop until pass"; `PROGRAM_LATENCY_NS` = 20,000 in slide 4.
  A write replaces the whole word (`mem[addr] <= wr_data`).
- The memory starts at 0 (`INIT_MEM`). No erase command.
- Flash logic clock 20 ns.

**Defaults:** read 200 ns, write 2 µs, burst interval 5 ns, page 256 bits (slide 1). Slide 4's 300 ns and 20 µs are
run as a sensitivity case.

**The model in RTL** (`rtl/nor_pim_array.sv`, new; `rtl/nor_flash.sv` is rewritten around it). The deck's models use
`#` delays, which neither Verilator's cycle model nor the FPGA can use as such. The same behaviour is made clocked and
synthesizable:
- Parameter `CLK_PS`, the clock period. Default 244,141 ps (4.096 MHz, HopCIM's always-on design point).
- Latencies in cycles: L = ceil(`READ_NS` / T), I = ceil(`BURST_NS` / T), P = ceil(`PROG_NS` / T), each at least 1.
  At the defaults L = 1, I = 1, P = 9.
- **Read:** a request (start address, burst length 1–16) is accepted in one cycle; word j of the burst is on
  `rd_data` from cycle L + j·I after it, with `rd_valid`, and `rd_last` with the last word. A new request may be
  accepted in the cycle the previous burst delivers its last word.
- **Write:** overwrites the page, as the deck's model does. The bus writes 32-bit words, so a write of one word is a
  read-modify-write of its page by the flash controller: wait until the owner lets it start, read the page (L
  cycles), merge the word, program (P cycles), read back to verify (L cycles), compare (1 cycle). A page that does
  not read back equal is programmed again, up to `MAX_LOOPS` = 4 times (the deck's "pgv-pgm loop until pass"), then
  a sticky error is set. Busy per word: 2L + P + 2 cycles when the owner allows it, 13 at the defaults.
- **Erase** (kept from version 1, for the existing NOR_CTRL register): a sector to 0, the deck's start state.
  `ERASE_NS` default 1 ms [A] (4,096 cycles at 4.096 MHz); the deck gives no erase time.
- **ECC** (an addition, not in the deck): SECDED Hamming code on every stored word.
  - Engine pages: 256 data bits + 9 check bits + 1 overall parity bit = 266 stored bits.
  - Depthwise store words: 64 + 7 + 1 = 72 bits (the classic (72,64) code; 56 bits used, 8 zero).
  - Encoded on every program, decoded on every read: one wrong bit is corrected, two are detected. Sticky flags and
    counters for corrected (CE) and uncorrectable (UE) reads. Parameter `ECC` (1 by default; 0 for the control).
  - The all-zero word is a valid code word, so the start state and erased sectors decode to 0.
- **Simulation only (Verilator):** fault injection on any stored bit (stuck-at, transient flip on the next n reads,
  weak cell needing n program loops, retention loss at power-on, and a second bit for double faults); the power-off
  model; the volatile negative control; protocol checks.

**Mapping onto HopCIM.**
- **Engine:** 4 arrays of 256-bit pages, 1,024 bits per page address. Array a holds the original's lanes 2a and
  2a + 1 (4 column words each) at page address {tile, row group}. A pass issues **one burst of 8 pages per array**
  (the 8 row groups of its tile) at its start. With L = 1 and I = 1 the words arrive exactly where the original's
  block-RAM reads arrived. For L > 1 the engine's existing sense wait (version 1) starts streaming L − 1 cycles later.
  I > 1 is rejected at elaboration (the engine consumes one row group per cycle).
- **Depthwise store:** one array of 64-bit words, 512 deep, single-word reads (burst length 1), one per store read,
  as before. The depthwise unit expects its word one cycle after the read, so the store must have L = 1; another
  latency is rejected at elaboration (a slower store would need a wait state in the unit: a redesign, not made).
- **Endpoint:** NOR_STATUS gains bits [4] engine CE, [5] engine UE, [6] store CE, [7] store UE (sticky; cleared by
  NOR_CTRL[3] with the verify errors). New counters 0x0F0 engine CE, 0x0F4 engine UE, 0x0F8 store CE, 0x0FC store UE.
  The existing registers keep their meaning; the sense counters now count page reads.
- **Benches:** the 4 bench edits of version 1's deviation 1 (an erase before rewriting a tile) are removed, because a
  write now overwrites. Waiting for the flash's ready before a weight write stays (§3.5 of `NOR_GATES.md`).
  `tb/nor_gseq_x.sv` keeps only the wait for ready; its erase-and-reprogram restore is removed.

## 3. Gates (pass criteria fixed now)

| Gate | Pass criterion |
|---|---|
| **V1 Baseline** | At the end, the main worktree's fingerprint equals `docs/nor/baseline_fingerprint.txt` (`sim/nor_fingerprint.sh`). Version 1's documents are unchanged (`git diff 53cd055` on `NOR_GATES.md`, `NOR_DESIGN.md`, `NOR_RESULTS.md`: 0 lines) |
| **V2 Model, unit** | A bench of `nor_pim_array` and `nor_flash` shows: (a) read latency exactly L cycles for (T, read) = (244.141 ns, 200 ns) → 1, (244.141, 300) → 2, (195.313, 300) → 2, (65.104, 200) → 4; (b) bursts of length 1–16: word j from cycle L + j, consecutive addresses, `rd_last` with the last word only, back-to-back bursts; (c) a write overwrites (bits change in both directions; random words read back exactly); busy exactly 2L + P + 2 cycles per word; (d) the start state and an erased sector read 0; (e) a weak cell needing k ≤ 4 loops passes with k program operations counted; k = 5 sets the sticky error and counts a failure; (f) ECC: for random words, each of the 266 (and 72) single-bit errors is corrected exactly with CE counted; each of the 35,245 (and 2,556) double-bit errors is flagged UE; no read returns wrong data without UE; (g) retention: contents survive power-off; the volatile control fails |
| **V3 Regression** | All 68 entries of `sim/run_all.sh` pass with default parameters; the expected-fail entry still fails |
| **V4 Differential** | `NOR_GATES.md` N3 exactly as written, with no exception: on the sequencer, stream, microphone (D4) and ResNet8 benches, every engine pass, every DWU result, the logits and the class are identical to the baseline `git archive 50aff35` |
| **V5 All clips** | `run_seq_allclips.sh d4` and `appd`: 4,890 clips each, 0 logit or class errors, 67,789 cycles each |
| **V6 Mutation** | The six mutant scripts of N5 give the same killed/survived result per mutant as the original |
| **V7 Formal** | `prove.sh`, `prove_count.sh`, `prove_net2.sh`, `prove_seq.sh`: the same verdicts as the original's logs. Allowed harness changes: helper assertions that the new model's control state is idle (proved like the others), the write inputs tied low as in version 1, the store probe reading the decoded word. Any other change is a deviation |
| **V8 Engine timing** | The engine bench for L = 1, 2, 3, 4 and widths 1–24: every pass meets interval D + L − 1 and done at t0 + D + L + 4, with exact results; every word the engine takes has the address {tile, row group} it needs (a simulation assertion); 32 page reads per pass |
| **V9 System** | (g) Retention: the three HopCIM-AP power-domain benches of N8 pass; with the volatile control they FAIL. (h) Faults on the microphone bench (`run_mic_tb.sh cim 15 1 d4`), ECC on: a stuck bit, a flip on every read and **a flip on a single read** of a used conv1 page each give a PASS with bit-exact outputs and CE = the number of faulty reads (1 for the single flip); two flipped bits in one used page are flagged (UE > 0, sticky flag); a fault in an unused tile gives PASS with CE = UE = 0; a single and a double fault in a used depthwise-store word give CE and UE. **Control, `ECC` = 0:** the stuck bit and the flip on every read FAIL (the faults matter), and the single-read flip passes unnoticed (version 1's result). (i) Counters: engine page reads = 32 × engine passes; store reads = the original's |
| **V10 SoC** | The 15 X-HEEP Verilator runs of N9 give the original's PASS lines |
| **V11 FPGA** | The D4 live-audio bitstream builds; the system clock meets timing. Predictions, reported: block-RAM tiles 83.5 ± 1; LUTs +3,000 to +6,000 against the original (5 decoders, 2 encoders, the page buffers) |
| **V12 Board** | (Run by the student.) N11's checks on the new bitstream: 60 runs exact at 67,856 cycles, live path without overrun at k = 1, 2, 4, microphone decisions equal to the golden model |
| **V13 Energy** | Sensing per inference [A] = page reads × 266 bits × (0.068–0.30 pJ) + store reads × 72 bits × the same; predicted 1.45–6.39 µJ for the engine (80,032 page reads). Power at U reported as [E] + [A] beside 27.96 µW. ECC logic energy is not in the 28-nm model and is reported as not modelled |

Also run again, as in version 1, and reported: the other four networks with their own benches, and the sweep
W1–W3 (every cycle file byte-identical to the original's).

**Timing sensitivity (reported, not gated).** Engine read latency L for: 4.096 MHz with 200 ns (L = 1) and 300 ns
(L = 2); 5.12 MHz with 300 ns (L = 2); 15.36 MHz, the FPGA's clock, with 200 ns (L = 4). Network cycles, worst hop
and the 20-ms deadline. The store stays at L = 1 in these runs (§2). Weight loading with a 20-µs write.

## 4. What this work cannot show

- The deck's numbers are the partner's design values, not measurements here.
- On the FPGA the model runs with the design point's cycle counts (L = 1, P = 9) at 15.36 MHz, so a read takes
  65 ns there, not 200 ns: the board checks function, not flash timing.
- No physical flash behaviour (margins, retention, disturb, endurance, temperature); ECC's silicon area and energy
  are not measured.
- The FPGA's block RAM stands in for the array; fault and power-off models are behavioural.

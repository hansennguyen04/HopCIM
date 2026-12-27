# Digital NOR-flash HopCIM, version 2: design

Branch `hopcim-digital-nor-cim`, on top of version 1 (`53cd055`). The design and the pass criteria were fixed
before any RTL was written, in `NOR2_GATES.md` (frozen in `0578790`). The results and every deviation are in
`NOR2_RESULTS.md`. Version 1's documents (`NOR_GATES.md`, `NOR_DESIGN.md`, `NOR_RESULTS.md`) are kept unchanged, and
the original HopCIM is left exactly as it was, in the main worktree (`BASELINE.md`).

Labels used here:
- [M] measured (RTL simulation, synthesis or the board).
- [E] HopCIM's 28-nm energy model.
- [A] an analytical estimate.
- [D] a value from the memory partner's NOR-flash deck (`ShareToNYCU.pptx`, slides 1–4). The deck is the partner's
  material and is kept out of git.

## 1. Summary

Version 2 changes two things in version 1, and nothing else:
- **The flash array is now the partner's behavioural model** (`mem_array_model_burst`, deck slide 4), made clocked
  and synthesizable (`nor_pim_array` in `rtl/nor_flash.sv`). Its behaviour:
  - a 256-bit page;
  - a burst read: one request, then one page per cycle, the address counting itself;
  - a write that replaces the whole page after the program time;
  - memory that starts at 0.
  Version 1 used a model of its own: 32-bit sub-arrays, erased cells reading 1, programming that could only clear
  bits, and an erase before every rewrite.
- **Every stored page carries an error-correcting code** (SECDED Hamming: single-error correction, double-error
  detection). This is not in the deck. It is the standard answer in flash memories to cells that read wrong.

These two changes resolve version 1's two failed gates:
- **N3 (unprogrammed flash read −1):** the partner's memory starts at 0, and 0 is a valid code word. Unprogrammed
  pages now read 0, as the original's block RAM does.
- **N8 (a single flipped read went unnoticed):** each wrong bit is now corrected and counted, and two wrong bits
  in a page are flagged.

As in version 1, the flash **takes part in every computation**: each pass reads its tile from the flash arrays,
and the pages go straight into the unchanged multipliers and adder trees. There is no SRAM copy of the weights.

**Unchanged:**
- the MFCC front-end, and the DS-CNN with its trained weights;
- the int8 × b-bit arithmetic with exact 48-bit sums;
- the layer sequencer and the depthwise datapath;
- the window and live-audio paths, and HopCIM-AP;
- the firmware;
- the register map (registers are only added).

## 2. Architecture

The blocks with a heavy border are the ones that changed from the original HopCIM.

```mermaid
flowchart LR
  MIC[PDM microphone] --> FE[cim_fe<br/>MFCC front-end]
  FE --> XR[input vector<br/>register file]
  CPU[X-HEEP RISC-V CPU<br/>firmware unchanged] -- OBI --> EP[cim_endpoint<br/>+ NOR_CTRL / NOR_STATUS / 10 counters<br/>writes held while a flash is busy]
  EP --> SEQ[cim_seq<br/>layer sequencer]
  SEQ -- start, tile, width --> ENG
  XR --> ENG
  subgraph ENG[cim_engine]
    direction TB
    CTL[flash controller<br/>read-modify-write, program-verify loop,<br/>SECDED encode]
    ARR[(4 PIM arrays, partner's model<br/>page = 256 data + 10 ECC bits<br/>one burst of 8 pages per pass)]
    DEC[4 SECDED decoders<br/>correct 1 bit, flag 2]
    ARR --> DEC
    CTL --> ARR
    DEC -- "1,024 weight bits per cycle" --> MUL[128 multipliers int8 x b bits<br/>adder trees, 48-bit sums<br/>unchanged]
  end
  ENG -- results --> SEQ
  SEQ --> DWU[depthwise unit<br/>datapath unchanged]
  DWS[(DW store: 1 PIM array<br/>512 words of 64 + 8 ECC bits<br/>one read per weight word)] --> DWU
  EP -- weight writes --> CTL
  EP -- store writes --> DWS
  classDef changed stroke-width:3px;
  class CTL,ARR,DEC,DWS,EP changed;
```

| Block | Original HopCIM (`50aff35`) | Version 1 (`53cd055`) | Version 2 (this design) |
|---|---|---|---|
| Engine weight array | 32 block RAMs (8 lanes × 4 word banks), written like SRAM | 32 flash sub-arrays of 32 bits; 8 senses of 1,024 bits per pass | **4 PIM arrays of 266-bit pages** (256 data + 9 check + 1 parity); one burst of 8 pages per pass |
| Array model | — | Own model: erased = 1, a pulse clears bits, erase before rewrite | **The partner's model:** starts at 0, a write replaces the page, burst read |
| Reliability | — | Program-verify; a wrong read goes unnoticed | Program-verify loop (up to 4) **and SECDED on every page and store word** |
| Weight write | 1 cycle per 32-bit word | Program pulse + verify: 46 cycles per word | **Read-modify-write of the page: 2L + P + 2 = 13 cycles per word** at the defaults |
| Engine timing | Done at t0 + D + 5, next start at t0 + D | Done at t0 + D + C + 4, next at t0 + D + C − 1 (C = sense cycles) | The same, with C = L, the read latency in cycles (L = 1 at the defaults: the original exactly) |
| DW store | 2 block RAMs (32 + 24 bits × 512) | 2 flash sub-arrays of 32 bits (8 cells unused per word) | **1 PIM array of 72-bit words** ((72,64) SECDED; 56 bits used) |
| Endpoint | — | NOR_CTRL, NOR_STATUS, 6 counters | **Plus** 4 ECC flags in NOR_STATUS and 4 ECC counters |
| Multipliers, adders, sequencer FSMs, DWU datapath, front-end, AP, live path, firmware | — | Unchanged | Unchanged |

## 3. The partner's model, and how it was made into RTL

The deck's two Verilog models (`mem_array_model`, slide 3; `mem_array_model_burst`, slide 4) describe the array
with `#` delays. Neither Verilator's cycle model nor an FPGA can run `#` delays as such, so the same behaviour is
written as a clocked state machine, with every time converted to cycles of the system clock.

| Deck [D] | RTL (`nor_pim_array`, `nor_flash`) | Note |
|---|---|---|
| `DATA_W` = 256, 256 sense amplifiers (slide 1) | `W` = 256 data bits per page; stored page 266 bits with ECC | ECC is an addition |
| Read 200 ns (slide 1, slide 3's `#200`); slide 4: `READ_LATENCY_NS` = 300 | `READ_NS` = 200; L = ceil(200 ns / 244.141 ns) = **1 cycle** at 4.096 MHz | 300 ns runs as a sensitivity case (L = 2) |
| Burst: one command, the address counter increments itself (slides 1, 2); `BURST_MAX` = 16, `BURST_WORD_INTERVAL_NS` = 5 | Request with start address and length 1–16; word j on `rd_data_o` at cycle L + j·I, `rd_valid_o`, `rd_last_o` | I = ceil(5 ns / T) = 1. I > 1 is rejected, because the engine takes one row group per cycle |
| Write 2 µs (slide 1, slide 3's `#2000`); slide 4: `PROGRAM_LATENCY_NS` = 20,000 | `PROG_NS` = 2,000; P = **9 cycles** | 20 µs runs as a sensitivity case (P = 82) |
| `mem[addr] <= wr_data`: a write replaces the word | The same: `mem[wa] <= wd` after P cycles | Version 1's "a pulse can only clear bits" is gone |
| "pgv-pgm loop until pass" (slide 1) | The controller reads the page back after each write and programs again, up to `MAX_LOOPS` = 4; then a sticky verify error | The deck gives no loop limit; 4 is [A] |
| `INIT_MEM`: the memory starts at 0 | `initial` fill with 0 (block-RAM contents on the FPGA) | This is what fixes N3 |
| No erase command | Erase kept from version 1 (NOR_CTRL), now filling 0: `ERASE_NS` = 1 ms [A] (4,096 cycles), then one cycle per page | Only for the existing register; the firmware never uses it |
| Flash logic clock 20 ns | The array runs on the system clock | — |

**The write path.** The bus writes 32-bit words, but the array is written a whole 256-bit page at a time. A weight
write is therefore a **read-modify-write** of its page, run by the flash controller in `nor_flash`:

```mermaid
sequenceDiagram
  participant B as bus (endpoint)
  participant C as flash controller
  participant A as PIM array
  B->>C: write word w of page p (taken when w_rdy_o)
  Note over C: waits until no pass is in flight (go_i)
  C->>A: read page p (L cycles)
  A-->>C: 266 stored bits, decoded (a wrong bit is corrected)
  Note over C: merge word w, SECDED-encode, 1 cycle
  C->>A: write the page (P cycles)
  C->>A: in the cycle after the write lands: read back (L cycles)
  A-->>C: compare with what was written
  alt equal
    Note over C: done: 2L + P + 2 cycles (13 at the defaults)
  else different, loops left
    C->>A: write again (L + P + 1 more cycles)
  else 4 loops failed
    Note over C: sticky verify error, failure counted
  end
```

The read-back is requested in the cycle **after** the write lands, not in the same cycle. An FPGA block RAM read
in the cycle of a write to the same address may return the old word (Vivado warns of exactly this), which would
make a good write look failed.

## 4. Dataflow of one pass

```mermaid
sequenceDiagram
  participant S as cim_seq
  participant E as cim_engine
  participant F as 4 PIM arrays + decoders
  participant M as multipliers + adder trees
  S->>E: start (tile t, width b, bank) at t0, ready_o = 1
  E->>F: t0 + 1: one burst request, page {t, 0}, length 8, to all 4 arrays
  Note over F: L - 1 extra cycles when L > 1 (none at the defaults)
  loop row groups g = 0..7, one page per array per cycle
    F-->>M: 4 x 256 bits = 8 rows x 16 int8 weights of row group g, ECC-corrected
  end
  Note over M: bit-serial: D = max(8, b) cycles of input bits, as in the original
  M-->>S: 16 exact sums, done at t0 + D + L + 4
  S->>E: next start accepted at t0 + D + L - 1
```

- **Page mapping.** Array a holds the original's lanes 2a and 2a + 1 (4 column words each, 256 bits) at page
  address {tile, row group}. One page address read in all 4 arrays gives the 1,024 bits of one row group, exactly
  what the original's 32 block RAMs gave in one cycle.
- **Timing.** At L = 1, page g arrives in the cycle where the original's block RAM delivered row group g. The pass
  timing is therefore the original's to the cycle. A simulation assertion checks that every page the engine takes
  has the address {tile, row group} it needs.
- **The depthwise store** is read one 72-bit word per read (burst length 1), one cycle after the request, as the
  depthwise unit expects. Its read latency must be 1 cycle; a slower store would need a wait state in the unit, a
  redesign that was not made. Its own parameter (`NOR_DWS_READ_NS`) keeps it at L = 1 in the sensitivity runs.

**On the FPGA,** block RAM stands in for the arrays. Each array is written from a single statement (a page write or
the erase fill, never both in a cycle), so Vivado maps it to block RAM, not LUT-RAM (version 1's deviation 9).

**On a chip** each array is a NOR-flash macro with 256 sense amplifiers and a 256-bit page buffer, as in the deck.
The 8 pages of a pass come from one burst, so the macro needs one command per pass, not one per page [D, slide 2].

## 5. How version 2 resolves N3 and N8

**N3: unprogrammed pages.** Some benches run passes on tiles they never load, and never check those results.
- In version 1 an unprogrammed cell read 1, so those weights were −1, where the original's block RAM reads 0.
  The traces then differed from the original's in exactly those unchecked passes.
- In version 2 the arrays start at 0 (the deck's `INIT_MEM`), and the all-zero page is a valid code word (all check
  bits of zero data are zero). An unprogrammed page therefore decodes to 0 with no error flag, as on the original.
- An erased sector also reads 0.

**N8: the silent single-read flip.**
- In version 1 a weight bit flipped on one read was multiplied by an input of zero and changed nothing; nothing
  noticed it.
- In version 2, every read of the engine and of the store goes through a SECDED decoder:
  - one wrong stored bit (data, check or parity) is corrected before it reaches the multipliers, and counted (CE);
  - two wrong bits in one page are flagged as uncorrectable (UE).
  - Both flags are sticky in NOR_STATUS, and both counts are readable.
- The single-read flip is now corrected and counted as 1 CE, whatever the input it meets.

**What ECC does not change.**
- Three or more wrong bits in one page can be miscorrected without a flag. This is a property of every SECDED code.
- The unchanged firmware never reads the new flags. A system that relies on them would need firmware that reads
  NOR_STATUS and reacts, for example by reloading the page.

## 6. Every modification and why it is needed

Version 1's modifications (`NOR_DESIGN.md` §4) that still apply are not repeated. They are: the endpoint's held
grants, `ready_o` waiting for the flash, the power events in `tb/ap_pd_sim.svh`, the formal file lists and tie-offs,
the `-I tb` fix, `XH=` in `run_soc.sh`, and the mutant anchors.

| # | File | Change in version 2 | Why it is needed |
|---|---|---|---|
| 1 | `rtl/nor_flash.sv` (rewritten, 554 lines) | Five parts in one file: `nor_pkg` (ns to cycles, the Hamming code's positions and masks); `nor_secded_enc` and `nor_secded_dec` (any width); `nor_pim_array` (the partner's model, clocked); `nor_flash` (NSUB arrays side by side, the read-modify-write and program-verify controller, erase, ECC flags, 7 counters). Simulation only: fault injection (stuck-at, flip on the next n reads, weak cell, retention loss, a second bit), power events, the volatile control, protocol checks, busy-cycle and fault-hit counts | The subject of the request. One file keeps every existing file list valid |
| 2 | `rtl/cim_engine.sv` | One `nor_flash` with 4 arrays of 256 bits, `DEPTH` = 8 × TILES, sector = 1 tile. The pass's burst request goes out the cycle after the start (`nreq`). The time parameters (`NOR_CLK_PS`, `NOR_READ_NS`, `NOR_BURST_NS`, `NOR_PROG_NS`, `NOR_ERASE_NS`, `NOR_LOOPS`, `NOR_ECC`) give L, I and P; each can be set by a define. New outputs `nor_ce_o`, `nor_ue_o`; 7 counters. A simulation assertion on the page address | One burst per pass is the deck's read mode. The parameters carry the deck's nanoseconds to cycles at any clock |
| 3 | `rtl/cim_seq.sv` | The DW store is one `nor_flash` with 1 array of 64 bits ((72,64) SECDED), single-word reads. Its read latency has its own parameter (`NOR_DWS_READ_NS`), and an elaboration error if it exceeds one cycle. New outputs `dws_ce_o`, `dws_ue_o`; 7 counters | The depthwise unit reads its weights during computation, so its store is a CIM weight memory too. Its datapath expects the word one cycle after the read |
| 4 | `rtl/cim_endpoint.sv` | NOR_STATUS bits [4]–[7] (engine CE, engine UE, store CE, store UE; cleared with the verify errors by NOR_CTRL[3]); counters at 0x0F0–0x0FC | Software access to the ECC results |
| 5 | `tb/tb_cim_seq.sv`, `tb_cim_ap.sv`, `tb_cim_mic.sv`, `tb_cim_stream.sv` | **Restored to the original** (`50aff35`): version 1's erase before rewriting a depthwise tile is removed | A write now overwrites, as in the deck's model |
| 6 | `tb/tb_cim_engine.sv` | The engine at an explicit clock and read time (L = 1–4); fails on a verify error, a CE or UE, a failed program, or page reads ≠ 32 × checked passes | Gate V8 |
| 7 | `tb/tb_nor_flash.sv` (rewritten) | Unit bench of the model: 5 arrays at (L, I) = (1,1) … (4,1), (2,2); 4 flash instances at the 4 clock/read configurations; weak cells; fault modes; exhaustive single and double errors on a 266-bit page and a 72-bit word; retention | Gate V2 |
| 8 | `tb/nor_count.sv` (new) | Counts engine passes and store reads by binding into the engine and the sequencer | Gate V9 (i): page reads = 32 × passes; store reads = the original's |
| 9 | `tb/nor_gseq_x.sv` | Reduced to the wait for `w_rdy_o`: version 1's erase-and-reprogram restore is removed, and the weight loop is the original's | A write overwrites |
| 10 | `formal/gseq_formal.sv`, `gseq_formal_all.sv`, `seq_formal.sv`, `seq_pair.sv`, `seq_bind.sv`, `tb_all.sv` | Helper assertions that the arrays' write state is idle (`n_arr`, and `n_arrd` for the store); the simulation fills of the arrays now write random 266-bit and 72-bit words; the store probe decodes the stored word with `nor_secded_dec` | The harness changes allowed by V7: the new model's control state, and the store probe reading the decoded word |
| 11 | `sim/run_nor_unit.sh`, `run_nor_system.sh` (rewritten); `run_nor_diff.sh`, `nor_formal_compare.sh`, `run_nor_soc.sh`, `run_nor_networks.sh` (logs renamed `nor2_*`); `run_nor2_sense.sh`, `run_nor2_sweep.sh`, `nor2_mutant_compare.sh` (new) | The gate scripts of version 2 | Version 1's logs (`nor_*`) are kept as they were |
| 12 | `model/nor2_energy.py` (new) | Sensing energy from the counted page reads (266 bits each) and store reads (72 bits each) | Gate V13 |

Nothing was changed in: `cim_fe`, `cim_gseq`, `cim_audio`, `cim_log2fix16`, the DWU datapath, the multipliers and
adder trees, the firmware (`sw/`), the X-HEEP patches (`xheep/patches`), the vectors, the golden outputs, or any
check of the original's benches.

## 7. What is synthesizable, what is a behavioural assumption, and what cannot be checked in RTL

| Level | Items | How it is checked here |
|---|---|---|
| **Synthesizable digital logic** (on the FPGA and in every simulation) | The PIM array's read and write sequencing (burst counter, latency counters, page register); the flash controller (read-modify-write, program-verify loop, erase); the SECDED encoders and decoders; ECC and verify flags; counters; the engine's read wait; the endpoint's grants and registers | RTL simulation, formal proofs (timing), FPGA synthesis and timing (V11), the board (V12) |
| **Behavioural model of the cells** (synthesizable, but it stands in for physics) | One bit per cell; a write replaces the page exactly; the memory starts at 0; times are parameters taken from the deck [D] (read 200 ns, write 2 µs, burst interval 5 ns) or assumed [A] (erase 1 ms, 4 loops) | Checked for self-consistency (V2) and with the whole system (V3–V10). The times are not measured |
| **Simulation-only models** (`ifdef VERILATOR`) | Fault injection (stuck-at, flips on the next n reads, a weak cell needing n loops, retention loss at power-on, double faults); power-off and power-on events; the volatile negative control; protocol checks | V2 and V9. They show how the *architecture* reacts to such events, not how often the events occur |
| **Physical, not verifiable here** | Sense margins, threshold-voltage distributions, read disturb, retention time, endurance, temperature, the high-voltage pumps, read and program energy, macro area, the silicon cost of ECC | Not checked. Every flash energy figure is [A]; no area figure is given for the flash |

On the FPGA the model runs with the design point's cycle counts (L = 1, P = 9) at the FPGA's 15.36 MHz, so a read
takes 65 ns there, not 200 ns. The board checks function, not flash timing.

## 8. Software interface (added registers)

| Offset | Name | Access | Content |
|---|---|---|---|
| 0x0D0 | NOR_CTRL | W | [0] erase engine tile [16+:TW]; [1] erase every engine tile; [2] erase the DW store; [3] clear the verify and ECC flags. Held until every unit is idle and both flashes are ready (version 1) |
| 0x0D4 | NOR_STATUS | R | [0] engine flash ready, [1] engine verify error, [2] DW store ready, [3] DW verify error (version 1); **[4] engine CE, [5] engine UE, [6] store CE, [7] store UE** (sticky) |
| 0x0D8 / 0x0DC / 0x0E0 | NOR_ESENSE / NOR_EPULSE / NOR_EFAIL | R | Engine: page reads, program operations, failed programs |
| 0x0E4 / 0x0E8 / 0x0EC | NOR_DSENSE / NOR_DPULSE / NOR_DFAIL | R | DW store: the same |
| **0x0F0 / 0x0F4** | NOR_ECE / NOR_EUE | R | Engine: corrected reads, uncorrectable reads |
| **0x0F8 / 0x0FC** | NOR_DCE / NOR_DUE | R | DW store: the same |

The existing registers and windows are unchanged, and the original firmware runs unchanged (V10, V12). It never
reads the new registers, so corrected and uncorrectable reads are not reported to the software; the benches check
them instead.

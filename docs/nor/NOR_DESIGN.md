# Digital NOR-flash HopCIM: design

Branch `hopcim-digital-nor-cim`, forked from `50aff35`. The design choice and the pass criteria were fixed
before any RTL was written, in `NOR_GATES.md` (frozen). The results and all deviations are in `NOR_RESULTS.md`.
The original HopCIM is left exactly as it was, in the main worktree (`BASELINE.md`).

Labels used here:
- [M]: measured (RTL simulation, synthesis or board).
- [E]: HopCIM's 28-nm energy model.
- [A]: an analytical estimate.
- [P]: a value printed in Hu et al., *Micromachines* 14 (2023) 1175.

## 1. One-paragraph summary

In HopCIM, the array that holds the weights sits beside 128 multipliers. Every bit-serial pass reads one tile
(8 rows × 16 int8 columns, 1 KiB) from that array, one group of 8 rows per cycle, and multiplies it by the input
vector.

In this branch, that array is a **NOR-flash array**, modelled in `rtl/nor_flash.sv`:
- **Every pass senses its tile from the flash.** It does this in 8 senses of 1,024 bits, which go straight into
  the same multipliers and adder trees as before.
- **There is no SRAM copy and no reload.** The flash holds the only copy of the weights.
- **The depthwise unit's weight store is flash too** (a second instance of the same model, 56 bits per sense).

This is digital CIM as Hu et al. define it (their Fig. 1b): the weights are read out by sense amplifiers, then
multiplied and summed by digital logic next to the array. It is style C in `DIGITAL_NOR_REVIEW.md`.

**Everything else is unchanged:**
- the MFCC front-end and the DS-CNN with its trained weights;
- the int8 × b-bit arithmetic with exact 48-bit sums;
- the layer sequencer and the depthwise datapath;
- the window and live-audio paths, and HopCIM-AP;
- the register map (new registers are only added) and the firmware.

## 2. Architecture

The blocks drawn with a heavy border are the ones that changed.

```mermaid
flowchart LR
  MIC[PDM microphone] --> FE[cim_fe<br/>MFCC front-end]
  FE --> XR[input vector<br/>register file]
  CPU[X-HEEP RISC-V CPU<br/>firmware unchanged] -- OBI --> EP[cim_endpoint<br/>+ NOR_CTRL / NOR_STATUS / counters<br/>writes held while a flash programs]
  EP --> SEQ[cim_seq<br/>layer sequencer]
  SEQ -- start, tile, width --> ENG
  XR --> ENG
  subgraph ENG[cim_engine]
    direction TB
    ARR[(NOR-flash array<br/>rtl/nor_flash.sv<br/>32 sub-arrays x 32 bits<br/>one sense = 1,024 bits)]
    ARR -- "8 senses per pass" --> MUL[128 multipliers int8 x b bits<br/>adder trees, 48-bit sums<br/>unchanged]
  end
  ENG -- results --> SEQ
  SEQ --> DWU[depthwise unit<br/>datapath unchanged]
  DWS[(DW store: NOR flash<br/>2 sub-arrays, 512 words<br/>56 bits per sense)] --> DWU
  EP -- program / erase --> ARR
  EP -- program / erase --> DWS
  classDef changed stroke-width:3px;
  class ARR,DWS,EP changed;
```

| Block | Original HopCIM (50aff35) | This branch | Kind of change |
|---|---|---|---|
| Engine weight array | 32 block RAMs (8 lanes × 4 word banks), 1 KiB per tile, written by the CPU like SRAM | `nor_flash` with 32 sub-arrays, sector = 1 tile; written by program-verify; erased per tile | Memory technology (the subject of this study) |
| Engine timing | Done at t0 + D + 5, next start at t0 + D, with D = max(8, b) | Done at t0 + D + C + 4, next start at t0 + D + C − 1, with C = `SENSE_CYC`. C = 1 (the default) gives the original exactly | Sense time made a parameter |
| Engine `ready_o` | gap == 0 | gap == 0 and the flash is idle | Programming blocks the array |
| DW store | 2 block RAMs (32 + 24 bits × 512) | `nor_flash`, 2 sub-arrays × 32 bits × 512; the top 8 cells stay erased | Memory technology |
| Endpoint | — | Registers NOR_CTRL, NOR_STATUS and counters at 0x0D0–0x0EC. WEIGHTS and DWSTORE writes are held while their flash is busy. Unit starts are held while either flash programs | Software access to the new operations |
| Multipliers, adders, sequencer FSMs, DWU datapath, front-end, AP, live path | — | Unchanged | — |

## 3. Dataflow of one pass

```mermaid
sequenceDiagram
  participant S as cim_seq
  participant E as cim_engine
  participant F as NOR array (sense amps)
  participant M as multipliers + adder trees
  S->>E: start (tile, width b, bank) at t0, ready_o = 1
  Note over E: C - 1 cycles: the tile is being sensed (none when C = 1)
  loop row groups g = 0..7, one per cycle
    E->>F: sense {tile, g}
    F-->>M: 1,024 bits = 8 rows x 16 int8 weights
  end
  Note over M: bit-serial: D = max(8, b) cycles of input bits, as in the original
  M-->>S: 16 exact sums, done at t0 + D + C + 4
  S->>E: next start accepted at t0 + D + C - 1
```

**On the FPGA,** the block RAM stands in for the flash. It is read in the same order, and at the same cycles as
the original's block RAM: one row group per cycle, with the address registered. The sense-amplifier output latch
is that registered output, which holds its value until the next sense.
Each sub-array is written from a single statement (program data, or all ones for an erase; the two never write in
the same cycle). With two separate write statements Vivado builds the arrays from LUT-RAM, which does not fit the
device (`NOR_RESULTS.md`, deviation 9).

**On a chip** this would be 1,024 sense amplifiers and 8 senses per pass. At 26 ns per sense on a 2,048-cell
bitline [P, Table 2], the 8 senses take 208 ns. That is shorter than one 244-ns cycle at 4.096 MHz, so C = 1 holds
[A].

With Hu et al.'s 128 amplifiers instead, a tile needs 64 senses, and C would be 3 (at 10.9 ns per sense) or
7 (at 26 ns). §5 of `NOR_RESULTS.md` gives the measured cycles for those values.

**Loading weights.** Loading is now a write process, where the original wrote weights like SRAM:
- Each CPU write to the WEIGHTS window becomes a program request for one 32-bit word of one sub-array:
  1. one sense of the word;
  2. one program pulse of `PROG_CYC` cycles, which only clears bits;
  3. one verify sense;
  4. more pulses if needed, up to `MAX_PULSES`.
- One word takes 46 cycles when one pulse is enough.
- The endpoint holds the bus grant until the flash can take the next request. The firmware therefore needs no
  change: it simply stalls.
- **A tile that already holds data must be erased before it is rewritten,** because a program pulse cannot set
  a 0 back to 1. This is done by writing NOR_CTRL with bit 0 set and the tile number in bits 16 and up; it
  takes `ERASE_CYC` + 8 + 2 cycles.
- At power-up the arrays are erased:
  - in simulation, by an `initial` block (all ones);
  - on the FPGA, by the bitstream's block-RAM contents, which are restored on every `board_run.sh`, because
    it reprograms the FPGA.
- The unchanged firmware writes every weight once after power-up, so it never needs an erase.

## 4. Every modification and why it is needed

| # | File | Change | Why it is needed |
|---|---|---|---|
| 1 | `rtl/nor_flash.sv` (new, 240 lines) | Flash macro model: sense port; program request with buffer; program-verify FSM; sector and whole-array erase; sticky verify error; five counters. Simulation only: fault injection, power events, a volatile negative control, protocol checks | The memory technology under study. Its behaviour (erased = 1, programming only clears bits, verify, erase) is what makes it flash, not SRAM |
| 2 | `rtl/cim_engine.sv` | The weight block RAMs are replaced by one `nor_flash`. Added `SENSE_CYC`, `w_rdy_o`, erase/clear inputs, error and counter outputs. `ready_o` also requires the flash to be idle. Programming starts only when no pass is in flight (`go_i = !busy_o`) | The array is sensed in place by every pass, so a program or erase must not overlap a pass. The sense time of a real macro may exceed one cycle (`SENSE_CYC`) |
| 3 | `rtl/cim_seq.sv` | The DW store's two block RAMs are replaced by `nor_flash` (ID 1). The store read is now a sense; the weight latch `wk_q` keeps its role. New ports for ready, erase, clear, error, counters | The depthwise unit reads its weights from the store during computation, so its store is a CIM weight memory too |
| 4 | `rtl/cim_endpoint.sv` | NOR_CTRL (0x0D0), NOR_STATUS (0x0D4) and six counters (0x0D8–0x0EC). Grants: weight and store writes wait for their flash to be ready; front-end, sequencer and network starts wait for both flashes to be idle; NOR_CTRL waits for every unit to be idle | Software needs erase and status. Holding the grant keeps the CPU's view of a write unchanged (the write completes when accepted), so the firmware is unchanged |
| 5 | `tb/tb_cim_engine.sv` | Waits for `w_rdy_o` before each weight write. The expected done time and interval include C. Prints the flash counters; a verify error counts as a test error | The program takes 46 cycles; the original bench wrote a word per cycle |
| 6 | `tb/tb_cim_seq.sv`, `tb_cim_ap.sv`, `tb_cim_mic.sv`, `tb_cim_stream.sv` | One added NOR_CTRL erase write before each depthwise "garbage" tile is written | These benches overwrite the depthwise tiles with random data to prove the unit never reads them. Flash cannot overwrite without erasing (a deviation; see the results) |
| 7 | `tb/ap_pd_sim.svh` | When the CIM or DWU power domain is switched off or on, the flash's power events are counted | Lets the HopCIM-AP power-down benches test retention (N8 g) |
| 8 | `tb/tb_nor_flash.sv`, `tb/nor_trace.sv` (new) | Unit bench of the model (N7). Trace binders used for the differential test (N3) | New tests |
| 9 | `formal/*.sv`, `formal/*.sh`, `formal/*.py` | `nor_flash.sv` added to the file lists. `-D NOR_FORMAL` (the array starts with any contents: resident weights). New ports tied off; the weight-write and erase inputs tied low. Helper assertions: `swait` = 0 and the flashes idle (`n_swait`, `n_nor`, and `n_dws` in the sequencer harnesses, which also tie the store write low and read the store word from the flash). R6's simulation (`-DSIM`) passes the weight write through and `tb_all.sv` waits for `w_rdy_o` | The proofs read the RTL. The tie-off is the assumption allowed by §3.6 of the gates, and is stronger. Induction needs the two new registers' values stated; the simulation needs the real weights (deviations 3, 13, 14, 15) |
| 10 | `sim/run_*.sh`, `sim/*mutants.py`, `syn/*.tcl`, `hopcim.core` | `nor_flash.sv` added to every file list | Build |
| 11 | `sim/run_energy_counts.sh` | `-I tb` added | A bug from before this branch: the original script cannot build `tb_cim_mic.sv`, which includes `ap_pd_sim.svh` |
| 12 | `sim/run_soc.sh` | The X-HEEP tree can be chosen (`XH=`) | The flash build needs its own X-HEEP tree, so the original's tree is not touched |
| 13 | `sim/run_nor_*.sh`, `model/nor_energy.py` (new) | The scripts for gates N3, N7, N8 and N9, and the energy estimate (N12) | New tests |
| 14 | `tb/nor_gseq_x.sv` (new), `sim/run_gseq_x.sh` | A copy of the labmate's sweep bench `tb/indep/tb_gseq_x.sv` (left untouched) whose weight loading waits for `w_rdy_o` and erases a tile before restoring it; the runner takes the bench from `TB=` | The original bench writes a word per cycle and restores cleared rows by writing over them; flash can do neither (`NOR_RESULTS.md`, deviation 11) |
| 15 | `sim/run_net2_mutants.py`, `sim/run_ad_mutants.py` | Three text anchors updated to the current `cim_gseq.sv` lines; the same mutations | The anchors were stale since `50150a7`, on the original too (deviation 12) |

Nothing was changed in: `cim_fe`, `cim_gseq`, `cim_audio`, `cim_log2fix16`, the DWU datapath, the firmware (`sw/`),
the X-HEEP patches (`xheep/patches`), the vectors, the golden outputs, or any check in any bench.

## 5. What is synthesizable, what is a behavioural assumption, and what cannot be checked in RTL

| Level | Items | How it is checked here |
|---|---|---|
| **Synthesizable digital logic** (on the FPGA and in every simulation) | Sense port and output latch; program buffer and program-verify FSM; erase FSM; verify-error flag; counters; the engine's sense wait; the endpoint's grants and registers | RTL simulation, formal proofs (timing), FPGA synthesis and timing (N10), the board (N11) |
| **Behavioural model of the cells** (synthesizable, but stands in for physics) | One bit per cell; erased = 1; a pulse clears bits (cell AND data); a whole pulse either works or not; erase restores all ones. Times are parameters (`SENSE_CYC` 1, `PROG_CYC` 41 ≈ 10 µs, `MAX_PULSES` 4, `ERASE_CYC` 4,096 ≈ 1 ms, shortened from real 1–100 ms) | Checked only for self-consistency (N7). The values are [A] |
| **Simulation-only models** (`ifdef VERILATOR`) | Power-off and power-on events (the cells keep their data; the address registers need no scrambling, because every sense loads its address before the data is used); the volatile negative control; fault injection (stuck-at, transient read flip, weak cell, retention loss); protocol checks | N7 and N8. These show that the *architecture* reacts correctly to such events; they say nothing about how often the events occur |
| **Physical, not verifiable here** | Sense margins, threshold-voltage distributions, read disturb, retention time, endurance, temperature, the high-voltage pumps, sense and program energy, macro area | Not checked. Every flash energy figure is [A]; no area figure is given |

## 6. Software interface (added registers)

| Offset | Name | Access | Content |
|---|---|---|---|
| 0x0D0 | NOR_CTRL | W | [0] erase engine tile [16+:TW]; [1] erase every engine tile; [2] erase the DW store; [3] clear both verify errors. Held until every unit is idle and both flashes are ready |
| 0x0D4 | NOR_STATUS | R | [0] engine flash ready, [1] engine verify error, [2] DW store ready, [3] DW verify error |
| 0x0D8 / 0x0DC / 0x0E0 | NOR_ESENSE / NOR_EPULSE / NOR_EFAIL | R | Engine flash: senses, program pulses, failed programs |
| 0x0E4 / 0x0E8 / 0x0EC | NOR_DSENSE / NOR_DPULSE / NOR_DFAIL | R | DW store: the same |

The existing registers and windows are unchanged. The firmware of the original runs unchanged (N9), but it never
reads the new registers, so a failed program is not reported to the software. The bench and the simulation stop
on it instead.

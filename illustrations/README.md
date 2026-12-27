# HopCIM illustrations

Fourteen verified figures of the HopCIM system:
- its architecture, and how it works stage by stage;
- the layout of every module (X-HEEP and HopCIM) and the paths between them: instructions, data, program load,
  interrupt, microphone, console; and inside the endpoint, which block writes which memory and what each wire carries;
- what a hop is: the 20 ms step that everything runs on;
- the whole pipeline;
- how the data (vectors, matrices, tensors) flows through every stage;
- how the data is mapped onto the CIM tiles and into every memory.

Every number in every figure comes from the HopCIM sources, not from memory: the RTL, the bit-exact golden models, the
frozen logs and documents. A verification script re-checks all of them (§3). In figures 13 and 14, every module box and
every connection also has the RTL or configuration lines that prove it (`src/structure.py`).

Built 2026-11-20 (figures 12–14 added 2026-11-21) from the working tree `~/APlus_Project/hopcim` (including the
uncommitted 2026-11-14 work) and its X-HEEP tree `~/APlus_Project/planenest/hw/x-heep`. The design
shown is the final baseline **S** (`docs/BASELINE_S.md`), with B1 left out.

## 1. The figures

Each figure comes in three formats, in `figures/`:
- `.pdf`: vector, fonts embedded, for the thesis or the paper;
- `.svg`: vector, text kept as text;
- `.png`: 200 dpi, for slides and for reading.

| # | Figure | What it shows | Answers |
|---|---|---|---|
| 01 | [`01_system_architecture`](figures/01_system_architecture.png) | The board, the FPGA and X-HEEP (CV32E20, SRAM, OBI bus, PLIC). The HopCIM endpoint and its blocks: `pdm_dec`, `cim_audio`, `cim_fe`, `cim_seq` (window path and layer sequencer) and `cim_engine` (128 tiles). Also the buses, the IRQ, the microphone pins and the clock | architecture |
| 02 | [`02_hop_operation`](figures/02_hop_operation.png) | One 20 ms hop as a timeline, in cycles: the front-end, the window path, the network layer by layer, CIM-engine use, and the CPU asleep apart from 263 cycles. Also the hop budget at 15.36 MHz and at 4.096 MHz, and the six stages in order | how it works, stage by stage |
| 03 | [`03_pipeline`](figures/03_pipeline.png) | Microphone to decision in four lanes: audio path, frame path, window path, network. For each step: the block that runs it, whether it runs on the CIM (and on which tiles, in how many passes), and what it outputs | the whole pipeline |
| 04 | [`04_dataflow_frontend`](figures/04_dataflow_frontend.png) | One real 30 ms frame through the front-end: waveform → 16×32 matrix → FFT step 1 (tile F1) → twiddles → FFT step 3 (tile F3) → \|X\| → the mel matrix on its 4 tiles → mel[40] → lraw[40]. Also the four-step FFT index maps and the CIM work per frame | data flow: front-end |
| 05 | [`05_dataflow_windowpath`](figures/05_dataflow_windowpath.png) | The real 1 s window: lraw ring 49×40 → normalised lmq → DCT matrix (int16 as two int8 tiles) → DCT output → int8 FEAT 49×10, the model input. Also the streaming rule | data flow: window path |
| 06 | [`06_dataflow_network`](figures/06_dataflow_network.png) | The real activations of all ten DS-CNN layers, each 25×5×64 map drawn as it is stored in ACT, through the pool to the logits ("yes", 125). Per layer: weights, MACs, tiles, passes, input offset and cycles in S | data flow: network |
| 07 | [`07_tile_map`](figures/07_tile_map.png) | What each of the 128 tiles holds (69 used, 59 free), and how full each kind of tile is. Depthwise tiles are 5.6 % full: 2.25 KiB of weights occupy 40 KiB of tiles | mapping: tiles |
| 08 | [`08_tile_layouts`](figures/08_tile_layouts.png) | The real int8 weights inside each kind of tile: F1, F3, MEL00/01/11/12, D1, D2, conv1, depthwise (block-diagonal, tap-major), the last depthwise group, pointwise, FC. Each panel says what its rows and columns mean | mapping: inside a tile |
| 09 | [`09_pass_gather`](figures/09_pass_gather.png) | How the sequencer builds a pass's 64-entry input vector: the conv1 window from FEAT (stride 2, SAME padding), the depthwise 3×3 taps (9 ACT words → 63 rows), the pointwise channels (10 words → 64 rows), and the pool → FC step | mapping: activations to passes |
| 10 | [`10_memory_layouts`](figures/10_memory_layouts.png) | The CPU's 256 KiB address window, and the layout of each memory: the weights across 32 BRAM banks, the two X banks, the ACT maps, and the audio ring, lraw ring, hop-max ring, FEAT ring, PARAMS, POOL and LOGITS | mapping: memories |
| 11 | [`11_engine_and_sequencer`](figures/11_engine_and_sequencer.png) | The bit-serial macro that HopCIM models, its cycle-exact FPGA emulation (BRAM → 128 DSPs → adder trees, with pass timing), and the four concurrent stages of the layer sequencer | architecture, inside |
| 12 | [`12_what_is_a_hop`](figures/12_what_is_a_hop.png) | What a hop is. (1) Hops and the overlapping 30 ms frames on real audio, and the moment a hop ends. (2) What one hop computes, as a share of the 1 s window. (3) How each hop moves the 1 s window on (50 hops, 49 frames). (4) The 150 hops of a real 3 s stream: audio, one new lraw column per hop, the window path's recomputes, and the decisions | what a hop is |
| 13 | [`13_module_layout`](figures/13_module_layout.png) | Every module instance of the S bitstream, nested as in the RTL: the FPGA wrapper and its clock, `x_heep_system_i` (pad ring, CPU, debug, system bus with its per-master demux and crossbar, 4 RAM banks, every peripheral) and `cim_endpoint_i` with its modules. Six numbered paths: instruction fetch, loads and stores (the endpoint sits on the CPU data master's external port, no crossbar), program load over JTAG, the decision interrupt, the microphone pins, the console and LEDs. Addresses from X-HEEP's configuration | module layout, instruction and data paths |
| 14 | [`14_endpoint_datapath`](figures/14_endpoint_datapath.png) | Inside `cim_endpoint`: every memory of each module (with its size and width), which block writes and reads it, and what each wire carries: samples, start/done, x through the engine's two input ports, res[16], lraw, FEAT, ACT, POOL, LOGITS, the class. Also the engine's master select and where the CPU reaches each memory (its offset) | the datapath |

Figures 04–06 use one test clip, `yes/022cd682_nohash_0.wav` (the clip of `docs/MFCC_INT_SPEC.md` §4). Figure 04 uses
its loudest frame, frame 22.

Figure 12 uses the 3 s stream of the RTL testbench `tb_cim_stream` (`hopcim/model/gen_stream_vectors.py`). The stream
is three GSC test clips back to back: `go/4c6167ca_nohash_0.wav`, `_silence_/1845.wav` and `on/893705bb_nohash_13.wav`.
`extract.py` runs it hop by hop through the streaming golden model (`model/stream_int.py`). Before saving, it asserts
three things:
- every window equals the per-window reference;
- every new frame computed by the CIM mapping model equals the golden one;
- every hop's values and every decision equal the RTL test vectors in `hopcim/tb/stream_vec_cim/`, which the RTL
  passed (`sim/logs/stream_tb_cim_s.log`).

Panel 1 shows hops 23–26 of this stream (h = 26).

## 2. Folder contents

| Path | What it is |
|---|---|
| `figures/` | the 14 figures in `.pdf`, `.svg` and `.png` (42 files) |
| `VERIFICATION.md` | the verification report, 634 checks, written by `src/verify.py` |
| `run_all.sh` | rebuilds and verifies everything (about 1 minute) |
| `src/facts.py` | the fact registry: every number a figure prints, each with its source (a regex over a document, log, RTL file or patch, a path into the model extract, or a formula over other facts) |
| `src/structure.py` | the structure registry of figures 13 and 14: every module box and connection drawn, each with the source lines (regexes over the RTL, the X-HEEP patches and generated files, the firmware, the board script) that prove it |
| `src/extract.py` | step 1: runs `hopcim/model/{mfcc_int,cim_map,dscnn_int,cim_net_map,pdm_dec,stream_int}.py` on real test clips and on the testbench stream. Records the tensors at every stage, the 128 tiles' contents, the pass count per tile, the value ranges, and the stream hop by hop |
| `src/make_figures.py` | step 2: draws the figures from `facts.py` and the extract only |
| `src/verify.py` | step 3: the checks (§3) |
| `data/extract.json`, `data/extract.npz` | the model extract (numbers and arrays) |
| `data/figures_manifest.json` | each figure's hashes and its declared structural numbers; for figures 13 and 14 also the ids of the modules and connections drawn |

## 3. How the figures were verified

`./run_all.sh` rebuilds everything from the sources, then checks it. The result is in
[`VERIFICATION.md`](VERIFICATION.md): **634 of 634 checks pass**.

1. **Every fact against its source (348 checks).** Each number or code a figure prints is a fact in `src/facts.py`.
   Each fact is checked against one of three things:
   - its source file in `hopcim/`, by regex: frozen documents, simulation logs (`sim/*.log`), board logs, RTL
     parameters, X-HEEP patches;
   - the model extract;
   - a formula over other facts. Examples:
     - 307,200 cycles per hop = 15.36 MHz × 20 ms;
     - the 932 engine cycles of the front-end = Σ passes × max(8, b), which also equals the frozen table;
     - S's 67,841 cycles = the per-layer cycles of its testbench log, summed;
     - every address in figure 13 = a region base plus a peripheral offset from X-HEEP's configuration (patch 0002),
       printed as `0x2001_0000`; the RAM range is checked twice, from the generated package and from 4 × 32 KiB.
2. **The structure the figures draw, re-derived independently (256 checks).** These come from the models, the RTL and
   the documents, separately from `facts.py`:
   - **Tile allocation:** the mapping models' tile allocation equals the comment in `cim_seq.sv` and the table in
     `docs/SEQUENCER.md`.
   - **Pass counts:** 125 positions × 4 / 10 / 4 passes, plus 1, gives 7,501.
   - **Tensor shapes:** every tensor shape is checked.
   - **Tile layouts:** the rows and columns of each tile that hold weights are checked. For example, a depthwise tile
     has 63 weights, one per row.
   - **Gather and memory rules:** the conv1/depthwise gather formulas, the ACT and FEAT word layouts, the BRAM and X-bank
     banking, and the engine-arbiter priority are checked.
   - **Bit widths:** the input widths 17 / 17 / 22 / 14 / 9 bits are checked against the values observed on 98 clips
     (4,802 frames). This is a consistency check only: the widths are worst-case design bounds.
   - **The hop (figure 12):** these are checked:
     - the definitions of a hop and of the frame it starts, against `cim_audio.sv` and `stream_int.py`;
     - the window arithmetic: 50 hops = 16,000 samples, and the 49 frames end 160 samples before the window does;
     - the figure's stream data against the RTL test vectors that `tb_cim_stream` passed: every hop's lmx16,
       all-rows flag and window maximum, and every decision's class;
     - the decision runs drawn in the figure, and that the windows at hops 49, 99 and 149 are exactly the three clips.
   - **Module layout and datapath (figures 13, 14; 217 checks):**
     - each of the 78 boxes: its instantiation (module and instance name) in its parent's source file, or the
       memory's declaration with its size and width; and, for the 70 nested ones, that the parent is drawn too;
     - each of the 65 connections: the port connections or assignments that make it, e.g. the endpoint's
       `.ext_core_data_req_o(cim_obi_req)` in the wrapper (patch 0003), its interrupt as `cim_intr_vector[3]`, the
       PLIC's `irq_external` on `irq_i[11]`, or `xw_data_o[l] = wp_on ? ld_x : g2_x[l]` for the window path and the
       gather sharing port 2;
     - each figure draws exactly the registered modules and connections, no more and no fewer;
     - the 8 generated X-HEEP files used as evidence equal the hashes pinned in `hopcim/xheep/generated.sha256`, so
       the evidence is the configuration HopCIM builds, not a stale tree.
3. **Every rendered figure (30 checks).** For each figure:
   - the SVG, PDF and PNG exist and come from the same build;
   - every number printed in the SVG is a verified fact or a declared structural number. Structural numbers are tile
     and channel indices, axis ticks, and integers up to 16;
   - in figures 13 and 14, every printed address (`0x…`) is a verified fact.

   A wrong number typed into a figure fails this check, and so does a fact that no longer matches its source. Both
   cases were tested with planted errors, and both were caught. For figure 12, three planted errors were each caught:
   a wrong fact, a wrong number typed into the SVG, and one decision changed in the stream data. For figures 13 and
   14, five planted errors were each caught by exactly the expected check: a wrong address fact, a changed source line
   behind a connection (the interrupt line), a connection left out of the drawing, a generated X-HEEP file that no
   longer matches its pinned hash, and an address edited in the SVG.

**Exactness of the data panels.** The data in figures 04–06 is computed by the mapping models: the computation done
pass by pass on the 64×16 tiles, as the RTL does it. Before anything is saved, `extract.py` asserts that this equals the
golden models. The frozen claims behind this (`freeze/RESULTS.md`):
- **A4:** the front-end mapping equals the golden model on all 239,610 frames;
- **A2:** the integer network equals TFLite's reference kernels in every layer on all clips;
- **S3:** the RTL of S is bit-exact on all 4,890 clips. The assertion holds on the example clip and on all 98 survey clips.

**Reproducible.** Two builds give byte-identical PDF, SVG and PNG files.

**Visual check.** Every figure was rendered and read, looking for overlapping labels, clipping, and arrows that point
the wrong way.

### Found while verifying

- **Engine BRAM banks.** `docs/ENGINE_SPEC.md` §2 gives the weight banks as "512 × 32 bit" in "32 RAMB18". That
  describes the original 64-tile engine. With 128 tiles the RTL's address width (`AW = TW + 3`) gives banks of
  **1,024 × 32 bits in 32 BRAM tiles**, which matches the 128-tile cost table in `docs/SEQUENCER.md` §6. The figures use
  the 128-tile values. `ENGINE_SPEC.md` is a specification frozen before the RTL, and its §1 already says the engine
  grew to 128 tiles, so it was left as it is.
- **Front-end pass count.** "54 passes per frame (+2 for the DCT)" reads as 56. The real total is 32 + 16 + 4 + 2 = 54
  with the DCT included (`docs/MFCC_INT_SPEC.md` §2). This wording was corrected in `hopcim/PROJECT_CONTEXT.md` and in
  the backup's README. The same wording is still in `hopcim/docs/HOPCIM_PROPOSAL.md` line 70.
- **The testbench stream's clips.** The docstring of `hopcim/model/gen_stream_vectors.py` calls the stream "left",
  silence, "on". Its first clip is in fact `go/4c6167ca_nohash_0.wav`: the stream equals `tb/stream_vec_cim/samples.hex`
  exactly, and the first window is classified "go". Only the comment is wrong; the vectors and the RTL results are
  unaffected. The comment was left as it is.

**Figures 13 and 14 read the X-HEEP tree** at `~/APlus_Project/planenest/hw/x-heep` (upstream `b3eb3c8` with
`hopcim/xheep/patches` applied) and `planenest/hw/board_run.sh`. Without that tree, `xheep/setup.sh` recreates it.

## 4. Rebuild

```bash
cd ~/APlus_Project/HopCIM_Illustrations
./run_all.sh            # extract (planenest venv) → draw (defines venv, matplotlib 3.10.9) → verify (python3)
~/venvs/defines/bin/python src/make_figures.py 04_dataflow_frontend    # one figure only; then python3 src/verify.py
```

The extraction needs the GSC test set extracted at `~/APlus_Project/kws_gate/data/test` (4,890 clips). The backup keeps
it as `kws_gate/data/speech_commands_test_set_v0.02.tar.gz`.

To change a figure:
1. Edit `src/make_figures.py`.
2. Print numbers only through `v("key")`.
3. If a key is new, add it to `src/facts.py` with its source.
4. Re-run `./run_all.sh`. It fails if a number has no source, or if a source changed.

## 5. Notes for using the figures

- **Colours.** Each colour is one RTL block, always the same across figures:
  - grey: X-HEEP / CPU;
  - pink: `pdm_dec` and `cim_audio`;
  - orange: `cim_fe`;
  - green: the window path in `cim_seq`;
  - violet: the layer sequencer in `cim_seq`;
  - blue: `cim_engine`, the CIM tiles. A blue "CIM" badge or a blue panel frame marks a step computed on the tiles.

  Every box is also labelled, so no information depends on colour alone. Heat maps of signed data use a blue–grey–orange
  scale centred on 0, or on the zero point 83 for FEAT.
- **Cycle counts in figure 02.**
  - Each stage's worst case comes from its own RTL testbench: front-end ≤ 7,476, window path ≤ 4,719, network 67,841.
  - Their sum (80,036) is drawn next to the worst hop measured on the live path, 80,072 (hop monitor).
  - The network on the board takes 67,909 cycles go → interrupt. This adds the go store and the interrupt entry.
- **Figures 13 and 14 leave out** the clock and reset nets and the bus masters the live system does not use (X-HEEP's
  external masters, the DMA's, the debug module's own); figure 13 says so on the figure.
- **What the figures do not show.**
  - No energy numbers. These are model estimates only (`docs/ENERGY_ESTIMATE.md`).
  - No MLPerf® results. Any MLPerf number must be marked *unverified* (§11 of the backup README).
  - No FPGA resource figures.
- **Paper use.** The PDFs are made for reading at full page width (13 in). For one IEEE column, redraw the parts you need
  at 3.5 in; the paper figures in `hopcim/figures/` show that style.

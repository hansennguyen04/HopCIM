# The general convolution mode of `cim_gseq` (for ARM CNN-S): design note

**Frozen 2026-12-18 together with [`NET5_GATES.md`](NET5_GATES.md) (SHA-256 in `NET5_GATES.sha256`), approved by the student, before any RTL of
this mode was written.** It is the specification
the RTL is built to, and the one the flow's rule `net5` and the program model (`model/gseq_program_model.py`) were written from.

## 1. Why

Every row tile of every network built so far gathers at most 9 ACT words, so the engine (one pass every 9 cycles) sets the pace and the rule's
gather term (a pass waits until its words have arrived, one per cycle) has never decided a cycle count. ARM CNN-S's first convolution has one
input channel and a 10 × 4 kernel: one word per tap, 40 words per pass, so its pace is the gather's. The first convolution mode cannot run it
(it takes 1 × 1 or 3 × 3 kernels, one stride, SAME padding, square maps and 3, 16, 32 or 64 input channels). This note adds the smallest mode
that runs CNN-S's two convolutions and keeps the timing contract of the existing gather.

## 2. What changes, and what does not

- **One new build parameter, `GCONV`** (`cim_gseq`), with the endpoint's `SEQ_GCONV` and X-HEEP's FuseSoC flag `use_cim_gconv` (a new patch,
  `0011`, in `xheep/patches`). It needs `DENSE`. With `GCONV = 0` the RTL behaves exactly as today. Every other mode (convolution, add,
  pool, FC, dense) is unchanged in function and in cycles, also in a build with `GCONV = 1`.
- **New in a `GCONV` build:**
  1. a convolution record with `w6[25]` set runs in the general mode (below);
  2. row tiles up to 63 (6 bits; today 15), in the general mode and in the dense mode: the two high bits are `w6[24:23]`, zero in every
     program written so far.
- **Not changed: the result latch (24 bits of each sum).** The flow's old bound (largest |x − zero point| times the sum of |w|) gives 25 bits
  for CNN-S's second convolution. With the signs taken into account (each product at its own extreme of x − zero point, x any int8 value),
  accumulator + bias lies in −5,675,003 .. 4,564,481, inside 24 bits. This is a proof over every input, not a sample; the flow now computes it
  (`bounds`: `acc_reach`) and refuses a program that exceeds the latch. On the 6,890 test inputs the largest |sum| is 779,412.

## 3. The general mode

**Record** (a convolution record, type 0, with `w6[25] = 1`):

| Word | Bits | Field |
|---|---|---|
| w0 | [9:8], [11:10], [12] | source bank, destination bank, ReLU (as today) |
| w0 | [18:13] | Cout − 1, padded: 15, 31 or 63 (the output position takes 2, 4 or 8 words) |
| w0 | [22:19] | row tiles R, low 4 bits |
| w1 | [15:8], [23:16] | input zero point, output zero point (as today) |
| w2, w3, w4 | [13:0] | SX, SY, FY: byte steps of the input address for the next output column, the next output row, the next kernel row |
| w6 | [6:1], [15:7], [22:16] | column tiles C (1, 2 or 4), tile base, first parameter entry / 16 (as the dense mode) |
| w6 | [24:23], [25] | row tiles R, high 2 bits; 1 = general mode |
| w7 | [5:0], [11:6] | output width − 1, output height − 1 (each ≤ 64; at most 1,024 positions) |
| w7 | [17:12], [21:18] | taps − 1 (kernel height × width ≤ 64), kernel width − 1 (≤ 16) |
| w7 | [24:22] | input: 0 = one byte per pixel (one channel); 1, 2, 3, 4 = 1, 2, 4, 8 words per pixel (up to 8, 16, 32, 64 channels) |

**Gather.** Output positions in raster order (rows of `ow`, `oh` rows); for each, the C column tiles in order; for each, the R row tiles in
order (as today). A row tile holds `nt` taps: 64 in byte mode, 8 / words-per-pixel otherwise. Taps are in raster order of the kernel (`fy`,
then `fx`) and **run on across the row tiles of a chain**; they restart at tap 0 for every chain. The byte address of word `w` of tap
(`fy`, `fx`) at output (`oy`, `ox`) is

    a = oy · SY + ox · SX + fy · FY + fx · bpp + 8 · w        (bpp = 1 in byte mode, else 8 · words per pixel)

kept in running sums (no multiplier). The word read is `a >> 3` of the source bank. **Byte mode:** one word per tap; the byte in lane
`a & 7`, minus the input zero point, is written to engine row `k` (the tap's place in its row tile), one lane. **Word mode:** words per pixel
words per tap, all 8 lanes, minus the zero point, to rows `k · bpp + 8 · w`. VALID padding only: every address is inside the map (the flow
checks it). Rows that a row tile does not write keep older values; their weights are zero.

**Results.** As the dense mode: parameter entry = first entry + 16 · column tile + lane (bias, multiplier, right shift per channel), then
the requantisation of today. Position `p` (raster) writes its words at `(p << gl) + 2 c + half`, `gl` from the padded Cout (as today), into
the destination bank. Padded channels have zero weights and zero bias, so they hold the output zero point clamped by the activation.

**Timing contract (unchanged).** One word per cycle; it is written into the engine's input bank two cycles later and the vector is complete
at the third; a pass starts when its vector is complete, the engine is ready and the previous pass started at least 9 cycles before; a bank
may be gathered into again from the cycle after its pass started. **No cycle is added at a tap, row tile, column tile or position change, in
any mode.** The layer ends as today. The rule `net5` (`model/hopcim_flow.py`) is the existing pass loop with this mode's word count: one word per tap in
byte mode, words-per-pixel words per tap otherwise.

## 4. CNN-S under this mode

| Layer | Shape | Mode | Taps per row tile | Words per pass | R × C | Tiles | Passes |
|---|---|---|---:|---:|---|---:|---:|
| c0 | 49 × 10 × 1 → 40 × 7 × 28, 10 × 4, stride 1 × 1 | general, bytes | 64 | **40** | 1 × 2 | 2 | 560 |
| c1 | 40 × 7 × 28 → 16 × 4 × 30, 10 × 4, stride 2 × 1 | general, 4 words per pixel | 2 | 8 | 20 × 2 | 40 | 2,560 |
| d2 | 1,920 (read as stored: 64 × 32 = 2,048) → 16 | dense | | 8 | 32 × 1 | 32 | 32 |
| d3 | 16 → 128 | dense | | 2 | 1 × 8 | 8 | 8 |
| d4 | 128 → 12 | dense | | 8 | 2 × 1 | 2 | 2 |

84 tiles (128 on the board), 224 parameter entries, 5 records. ACT: the input (490 bytes) in bank 0, c0's map 1,120 words in bank 1, c1's
256 words in bank 0, then the dense layers as DNN-S. d2 reads c1's map as stored, two padded channels per position included; the flow puts
the weights' rows in that order (zero rows for the padded channels).

## 5. Checked before any RTL

- `model/gseq_program_model.py` executes a program as this note specifies (records, tiles and parameters only, not the model file). On
  DNN-S's frozen program it gives TensorFlow Lite Micro's outputs on all 4,890 inputs, every layer (that program passed in RTL and on the
  board). On CNN-S's program, results in `NET5_GATES.md` §4.
- The flow's rule `net5` equals `net4` on every operation of ResNet8, the anomaly detection network and DNN-S, and writes DNN-S's frozen
  program byte for byte (`hopcim_flow.py --self-check`).

## 6. Not in this mode

SAME padding, dilation, depthwise, 2 to 7 input channels in byte mode (they take one word per pixel instead), more than 64 output channels,
maps wider or taller than 64. The first convolution mode is not changed and still runs ResNet8.

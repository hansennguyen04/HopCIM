# `gseq_x`: a layer sequencer for a compute-in-memory engine. Design note for an independent implementer

**DRAFT, 2026-12-19. Not frozen.** Rules of the exercise: the cover sheet that comes with this note.

You are asked to write one SystemVerilog module, `gseq_x`, from this note alone. It drives an existing engine (`cim_engine.sv`, supplied) through
the layers of a small int8 neural network: it fetches input words, starts engine passes, rescales the results and stores them. A bench and a
set of practice programs are supplied. How you build the inside is up to you. Section 6 fixes **when** things happen at the module's ports.

## 1. Words used here

- **Cycle c:** one clock period. "Signal X in cycle c" is its value just before the rising edge that ends cycle c. A register written in
  cycle c shows its new value in cycle c + 1.
- **Tile:** 64 rows x 16 columns of int8 weights, held by the engine. There are up to 512.
- **Pass:** one engine operation. It multiplies a vector of 64 inputs by one tile and gives 16 sums.
- **Layer:** one record (section 4). It computes `P` output positions. Each position has `16 C` output bytes, from `C` **column tiles**.
  An input vector longer than 64 is cut into `R` **row tiles**.
- **Chain:** the `R` passes of one column tile at one position. The engine adds them up; only the last pass's 16 sums are used.

## 2. Ports

Parameters: `TW` = 9 (tile address width), `XB` = 24 (input width). One clock, active-low asynchronous reset.

| Port | Dir | Width | Meaning |
|---|---|---|---|
| `clk_i`, `rst_ni` | in | 1 | clock, reset |
| `start_i`, `nops_i` | in | 1, 4 | in a cycle with `start_i` high: run records 0 to `nops_i` - 1 (1 to 15). Only given while idle |
| `busy_o`, `done_o` | out | 1 | `busy_o` is high from the cycle after `start_i` until the run ends; `done_o` is high for one cycle, the first with `busy_o` low |
| `dsc_we_i`, `dsc_addr_i`, `dsc_data_i` | in | 1, 7, 32 | write a record word: address = {record (4), word (3)} |
| `prm_we_i`, `prm_addr_i`, `prm_field_i`, `prm_data_i` | in | 1, 11, 2, 32 | write one field of parameter entry 0 to 2,047: field 0 bias (signed, low 24 bits), 1 multiplier (unsigned, low 31 bits), 2 right shift (low 4 bits) |
| `act_we_i`, `act_re_i`, `act_addr_i`, `act_wdata_i`, `act_rdata_o` | in, in, in, in, out | 1, 1, 14, 32, 32 | activation memory from outside, only while idle: address = {bank (2), word (11), half (1)}. A read in cycle c gives its data in cycle c + 1. A 64-bit word is always written low half first, then high half; you may store it when the high half comes |
| `xw_we_o`, `xw_bank_o`, `xw_row_o`, `xw_mask_o`, `xw_data_o [8]` | out | 1, 1, 6, 8, 24 each | write up to 8 input rows of the engine (section 5) |
| `go_o`, `tile_o`, `accum_o`, `xbank_o`, `xbits_o` | out | 1, TW, 1, 1, 5 | start a pass (section 5). `xbits_o` is always 9 |
| `eng_ready_i`, `eng_done_i`, `res_i [16]` | in | 1, 1, signed 48 each | from the engine (section 5) |

Record, parameter and activation writes are only given while idle.

## 3. Memories inside the module

- **Activation memory:** three banks (0, 1, 2) of 2,048 words of 64 bits. Byte `l` of a word is bits `8l+7 : 8l`. Byte address `a` means word
  `a >> 3`, byte `a & 7`. A layer reads one bank and writes another, never the same.
- **Parameters:** 2,048 entries of (bias, multiplier, right shift).
- **Records:** 16 records of eight 32-bit words.

Read them as block RAMs: address in one cycle, data in the next.

## 4. Records, and what a layer computes

Two kinds of layer: **dense** (w6[0] = 1) and **general convolution** (w6[25] = 1). Exactly one of the two bits is set. Bits not listed are to be ignored.

| Word | Bits | Field |
|---|---|---|
| w0 | [5:4] | dense: words per row tile code; 0, 1, 2, 3 = 1, 2, 4, 8 words |
| w0 | [9:8], [11:10] | source bank, destination bank |
| w0 | [12] | activation: 1 = clamp from below at the output zero point |
| w0 | [18:13] | general: `16 C - 1` |
| w0 | [22:19] | `R`, low 4 bits |
| w1 | [15:8], [23:16] | input zero point `zin`, output zero point `zout` (signed bytes) |
| w2, w3, w4 | [13:0] | general: byte steps `SX` (next output column), `SY` (next output row), `FY` (next kernel row) |
| w6 | [6:1] | `C`: general 1, 2 or 4; dense 1 to 63 |
| w6 | [15:7] | first tile `T0` |
| w6 | [22:16] | first parameter entry / 16 |
| w6 | [24:23] | `R`, high 2 bits (`R` is 1 to 63) |
| w7 | [5:0], [11:6] | general: output width `ow` - 1, output height `oh` - 1 (each up to 64; `P = ow x oh`, up to 1,024) |
| w7 | [17:12], [21:18] | general: taps - 1 (kernel height x width, up to 64), kernel width `kw` - 1 (up to 16) |
| w7 | [24:22] | general: input format; 0 = one **byte** per pixel; 1, 2, 3, 4 = 1, 2, 4, 8 **words** per pixel |

**Order of work.** For each position (rows of `ow`, then the next row), for each column tile `c` = 0 to C - 1, for each row tile `r` = 0 to R - 1: fetch
the row tile's inputs into the engine, then one pass on tile `T0 + r C + c`, with `accum_o` = 0 for `r` = 0 and 1 otherwise. The inputs are
fetched again for every column tile. A dense layer has one position.

**Inputs of a row tile.** Every engine input is a signed byte minus `zin`, sign-extended to 24 bits.
- **Dense:** row tile `r` reads words `8 r + w` for `w` = 0, 1, .. (1, 2, 4 or 8 words). Byte `l` of word `w` goes to engine row `8 w + l`.
- **General:** the kernel's taps are numbered `t = fy x kw + fx`. A row tile holds `nt` taps: 64 in byte format, else 8 / (words per pixel). Tap `t` belongs to
  row tile `t / nt` and is its tap `k = t mod nt`; the last row tile may hold fewer. The byte address of tap `t` at output (`oy`, `ox`) is

      a = oy SY + ox SX + fy FY + fx B + 8 w        B = 1 in byte format, else 8 x (words per pixel); w = word of the pixel (0 in byte format)

  - **Byte format:** one word is read per tap. The byte at address `a` goes to engine row `k`; the other 7 lanes are not written.
  - **Word format:** words `w` = 0, 1, .. of each tap are read. Byte `l` goes to engine row `k B + 8 w + l`.
  - Every address is inside the bank. There is no padding.
- Engine rows that a row tile does not write keep old values. Their weights are zero, so they do not matter.

**Results.** Take the 16 sums of a chain's last pass. Lane `n` (0 to 15) of column tile `c` uses parameter entry `e = 16 x w6[22:16] + 16 c + n`:

    s = (low 24 bits of the sum, signed) + bias[e]
    h = (s x multiplier[e] + 2^30) >> 31                                   arithmetic shift
    v = h                                                if shift[e] = 0
        (h + 2^(shift[e] - 1) - (1 if h < 0 else 0)) >> shift[e]    otherwise, arithmetic shift
    y = v + zout, limited to 127 from above, and from below to zout if w0[12] is set, else to -128

**Where they go.** Position `p` (0, 1, .. in the order above), column tile `c`: lanes 0 to 7 are written as word `2 C p + 2 c` of the destination bank, lanes 8 to 15 as
the next word; lane `n` is byte `n mod 8`. All 16 lanes are always written.

## 5. The engine

- **Inputs.** It has two input banks of 64 rows. A write with `xw_we_o` fills up to 8 rows of bank `xw_bank_o`: lane `l` (0 to 7) holds a row whose number mod 8
  is `l`; for `xw_row_o` a multiple of 8 that is row `xw_row_o + l`. `xw_mask_o[l]` enables lane `l`. To write
  one row `q` alone: `xw_row_o` = `q` rounded down to a multiple of 8, and only mask bit `q mod 8` set.
- **Passes.** `go_o` high in cycle `p`, only when `eng_ready_i` is high, starts a pass with `tile_o`, `accum_o`, `xbank_o` of that cycle. `eng_ready_i` is then low for
  8 cycles, so passes start at least 9 cycles apart.
- **Results.** `eng_done_i` is high in cycle `p + 14`. `res_i` is valid from that cycle until the next pass's `eng_done_i`. Passes finish in order.
- **Reading the inputs.** The pass reads rows 0 to 7 of its bank first, then 8 to 15, and so on, one group per cycle. A bank may therefore be refilled while the pass still
  runs, if the first write comes at `p + 3` or later and the rows are written in ascending order.

## 6. Timing (the part this exercise is about)

One engine input write per cycle, and five numbers. `s` is the cycle in which `start_i` is high.

| | Rule |
|---|---|
| T1 | The first input write of a run is in cycle **s + 14** |
| T2 | Input writes follow each other **in every cycle**: no empty cycle at a tap, a row tile, a column tile or a position. One exception: T3 |
| T3 | Use the two input banks in turn. The first write into a bank may not come before the pass that uses its old contents has read them (`p + 3`, section 5). If T2 would put it earlier, wait, but no longer than until `p + 8` |
| T4 | A pass starts in the first cycle in which both hold: at least **1** cycle has passed since the last write of its inputs (last write in cycle `w`: `w + 1` at the earliest), and `eng_ready_i` is high (the engine's **9** cycles) |
| T5 | Let `p` be the start of a layer's last pass. The next layer's first input write is in cycle **p + 37**. After the run's last layer, `busy_o` is low from cycle **p + 32** |

Everything a layer stores must be in the activation memory before the next layer reads it, and before `busy_o` falls. Between `eng_done_i` of the last pass (`p + 14`) and
`busy_o` low (`p + 32`) there are 18 cycles to rescale 16 sums and store two words. Results arrive at most every 9 cycles, so rescaling two per cycle is enough.

T1 to T5 do not depend on data. If you find that they cannot be met, or that this note is unclear or contradicts itself, ask in writing (cover sheet).

## 7. What is not needed

Padding, strides through a separate mechanism (they are in `SX`, `SY`), depthwise layers, pooling, additions, reading a bank while writing it, error flags, starts while
busy, records outside the limits above.

## 8. Checking your design

`run.sh` builds the bench with your `gseq_x.sv` and runs the practice programs: random layers with their expected outputs. It reports wrong bytes, passes started while the
engine was not ready, and input rows overwritten while the engine reads them. It does not check T1 to T5 for you; you are free to check them yourself in any way.

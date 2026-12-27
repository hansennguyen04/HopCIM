# Digital NOR-flash compute-in-memory and HopCIM: review and appraisal

2026-12-26. A literature review and an architectural appraisal only: nothing in HopCIM was designed, changed
or run for it. Companion to [NORFLASH_REVIEW.md](NORFLASH_REVIEW.md), which mostly judged *analog* flash
CIM. This review judges *fully digital* flash CIM, starting from Hu et al., *Micromachines* 14:1175 (2023),
read in full.

Labels: **[M]** measured on HopCIM's RTL; **[E]** HopCIM's 28-nm energy model (about ×2 uncertain);
**[P]** a value printed in the paper; **[A]** my own estimate, with its assumptions in
[digital_bounds.py](digital_bounds.py) (output: [digital_bounds.log](digital_bounds.log)).

## 1. Short answer

1. **Your hypothesis is half right.** Compared with *analog* flash CIM, digital flash CIM really is easier
   to integrate and verify at the digital level. There are no ADCs, and every multiply-accumulate is an
   integer operation. HopCIM's bit-exact benches and its proved cycle formula keep their meaning. Compared
   with *HopCIM as it is*, it is not easier. The digital logic you would verify is the logic you already
   have and have already proved. Flash adds a program/erase/verify controller with variable durations, a
   reliability condition that RTL cannot check, and a custom memory macro.
2. **The paper's "fully digital" macro is a lookup table, not in-memory logic.** It stores precomputed
   products (W × {1, 3, 5, 7}). The input picks the wordline, and 128 sense amplifiers read 16 eight-bit
   products per read. Every product costs a sense-amplifier read. HopCIM does the opposite: it keeps its
   weights still and applies one input bit to 8,192 weight bits per cycle with tiny local logic.
3. **The decisive limit for digital flash is not precision but the cost of sensing each weight bit.**
   HopCIM changes tile on every pass (4 tiles rotate per position, 2,501 passes per inference [M]). Any
   style that senses flash while computing therefore costs **0.5–23× HopCIM's whole power at one decision
   per 320 ms** [A]. Only using flash as a *weight store* that fills SRAM tiles is cheap enough, and then the
   CIM is still SRAM.
4. **The unique capability is unchanged: weights held with zero power.** Its ceiling at U is still
   2.47 µW, or **18 % of 13.58 µW** [E]. The best digital-flash style keeps at most **1.0–1.9 µW (7–14 %)**
   before the flash macro's own standby and wake power [A]. "NVM weight store + digital CIM" is published
   (STT-MRAM near-memory macros, ROM-SRAM and SRAM-RRAM hybrids), and no flash silicon is available to
   measure it on.
5. **Verdict: no pivot (unchanged), with a correction.** My earlier review's "precision is the decisive
   limit" applies to analog flash only. Digital flash removes it, and sensing energy and macro access take
   its place. One digital-level item does strengthen your existing paper: HopCIM's timing method needs only
   a fixed-latency macro, so it carries over to NVM-backed digital CIM (§8).

## 2. The paper, read in full

### 2.1 How it works [P]

| Part | What the paper does |
|---|---|
| Array | 40-nm two-transistor SONOS NOR cell (select gate + charge-trap gate), one bit per cell. 1,024 wordlines × 8,192 bitlines = 8 Mb. A 64:1 column mux feeds 128 sense amplifiers (Sec. 5) |
| Read | Wordline at 2.5 V = the I/O supply, so no charge pump for reads. Bitline clamped at 0.35 V. Erased and programmed cell currents are about 6 µA apart (Fig. 8) |
| Sense amplifier | Clamp, inverter and latch, as in commodity NOR. 10.9 ns and 25.2 µA at a 1,024-cell bitline (1,024 fF), 6–26 ns over 128–2,048 cells (Table 2) |
| Multiply | A lookup. 4-bit weights, so a product lies in {−8W … 7W}: 16 bytes per weight. Inputs reduced to the odd values {1, 3, 5, 7} (even values by shifting, the sign separately), so 4 entries. The input value selects the wordline, and the sense amplifiers read the 8-bit product (Sec. 2–3) |
| Zero weights (CCLUTM) | 16 check bits per group of 16 lookup tables flag zero weights. *SA mask*: zero entries keep their place but their sense amplifiers are switched off. *Space compression*: zeros are removed, which saves space but adds decoding and read latency (Sec. 3, Table 1) |
| Accumulation | Kernels sharing an input channel lie along a wordline, and input channels along a bitline. Products are accumulated along the bitline in "continuous read" mode, which lowers the second read's sense current to 5.7–17.2 µA (Sec. 4, Fig. 10) |
| Results | Modified ResNet18 on CIFAR-10, 4-bit, 44.85 % zero weights, 93.04 % accuracy. Peak 75.18 TOPS/W (SA mask) or 67.25 (space compression, 51 % less storage). Accumulator 63.55 µW, decoder 30.37 µW. All from SPICE and software (Table 3 note) |

### 2.2 Strengths

- It names the right problem: analog flash CIM loses accuracy to the spread of multi-level cells (Sec. 1).
- One bit per cell with a wide window is a sound choice: the read stays a yes/no decision.
- The periphery is the commodity NOR read path, and the read needs no charge pump. Both lower the integration barrier.
- It exploits a real property of networks (45 % zero weights) in two ways, and it reports the trade-off between them.
- The sense amplifier is characterised against bitline load, and accuracy is reported on a real network.

### 2.3 Concerns

**Critical (affect the main claim):**

1. **No silicon.** Table 3 compares this simulation with one taped-out SRAM chip (DAC 2018) and with other
   simulations. The note under the table says so, but the comparison is not like for like.
2. **The energy cannot be rebuilt from the paper.** From its own sense currents (Fig. 10, Table 2), at an
   assumed 1.1 V, one 128-amplifier read costs 8.8–26 pJ and yields 16 four-bit multiply-accumulates
   (MACs). That is **1.2–5.5 TOPS/W**, against the reported 75.18. The gap is **7–64×** [A]. The paper does not
   state:
   - the supply voltage;
   - how operations are counted (whether skipped zero inputs count as work);
   - whether wordline drivers, decoders and bitline precharge are included.

   The same group's journal version (TVLSI 2023) reports "up to 39.9 TOPS/W" for the same network. The gap
   is unexplained, not disproved.
3. **"Peak" is one layer.** In Fig. 11b, layer 20 reaches about 75. The other 20 layers lie at roughly
   4–38 (read off the chart). No whole-network figure is given.
4. **Exactness is assumed, not shown.** 93.04 % is the 4-bit model's accuracy with error-free reads. The
   paper has no bit-error rate, Monte Carlo, temperature, retention or read-disturb analysis.

**Important:**

5. **The density claim is not quantified, and the lookup table works against it.**
   - The paper gives no mm² or TOPS/mm².
   - Storing products costs 4 eight-bit entries per 4-bit weight: 8× the plain weight, before zero
     compression.
   - My inference, not stated in the paper: a standard ResNet18 (about 11 M weights) would need far more
     than 8 Mb this way. So the evaluation must assume reloading or several macros, which the paper does not
     describe.
6. **The SRAM baseline is weak.** The paper cites modern digital SRAM CIM macros (27–254 TOPS/W, refs 6–8)
   but compares only with a 2018 65-nm binary macro.

**Minor:**

7. The "WL length" in Table 2 is really the bitline load.
8. Currents are called "power consumption".

### 2.4 What it supports

It is a plausible circuit-level design that keeps arithmetic integer and avoids ADCs, at 4 bits. It does not
support its efficiency claim at system level, any density advantage, or error-free operation. Certainty is
**very low**: one group, simulation only, accounting that cannot be reconstructed, and two versions that
differ by 1.9×.

## 3. What the wider literature shows

Search: OpenAlex d1–d8 plus the works citing both Hu papers (d9, 20 works), Crossref c8–c10, and web
searches w1–w4. Everything is in [QUERY_LOG.tsv](QUERY_LOG.tsv), and the sources are in
[sources_digital.csv](sources_digital.csv). Only abstracts were read, except for Hu 2023 (full text).

### 3.1 Digital flash CIM is a thin literature

- The two Hu papers [D1, D2] are the only digital NOR-flash CIM macros found. None of the 20 works citing
  them reports a digital flash CIM chip. Those that are flash CIM are analog: Cheng (JJAP 2026), Kim
  (*Adv. Sci.* 2026) and Gu (MEJ 2025) [D13, D14, D16].
- Macronix proposes "high-bandwidth digital CIM" in 3D NOR [D7]. Its target is matrix-vector work for large
  language models, which is bandwidth-bound, not microwatt keyword spotting.
- "Internally analog, externally digital" NOR multipliers [D12] are analog inside: a digital interface does
  not make the compute digital.

### 3.2 Digital, exact NVM CIM exists on silicon, as near-memory MRAM

The STT-MRAM near-memory macros of Chiu, You, Khwa et al. (foundry 22-nm MRAM) compute exactly at 8 bits: 22 nm, 8 Mb, 46.4–160.1 TOPS/W [D3];
53.6–190.2 TOPS/W, 436 GB/s, 576 accumulations [D4]. There are also a 64-Mb macro at 28 nm [D6] and a
whole nonvolatile processor with a measured **428.58 µs** from wake-up to response [D5].

Their abstracts name, as the *first* design challenge, "**high energy consumption in reading repetitious
weight data**" [D3, D4]. They answer it with weight-aware reads that cut weight accesses. This is the same
sensing cost that §5.2 computes for HopCIM. These are industrial designs, with access to a foundry MRAM
process. They show that digital NVM CIM works: weights are read out and then computed in logic. They also
show that the read is where the energy goes.

### 3.3 Digital in-flash logic still needs reliability engineering

- **Flash-Cosmos** (MICRO 2022) computes bitwise AND/OR inside NAND [D8]. Its abstract calls the earlier
  technique "unreliable because it is not designed to take into account the highly error-prone nature of NAND
  flash". The authors had to add a special programming mode to make results reliable. A digital result is not
  automatically an exact one.
- **PRIM** (2026) shows that digital NVM logic which writes its outputs into cells wears the cells out
  [D9]. HopCIM's reads would not do that.

### 3.4 Non-volatile weight store + volatile compute is an established pattern

- ROM-SRAM hybrid CIM has its own survey [D10].
- Hybrid SRAM-RRAM in-memory computing puts weights in zero-standby RRAM [D11].
- My earlier review covered nvSRAM-CIM and WITINMEM's power-down.

### 3.5 Process facts

- Infineon's 40-nm SONOS cell is two transistors with one bit per cell; its eCT cell is 1.5 transistors
  [D18, D21].
- The Cypress/UMC 40-nm SONOS licence is reported as needing about five extra masks [D19].
- SkyWater's open SKY130 PDK lists SONOS cells with SPICE models [D20]. I did not check whether they are
  complete enough for macro design.
- No cell area in µm² was found for 40-nm eFlash.

## 4. HopCIM as a host for digital flash

| HopCIM property | Fit with digital flash | Why |
|---|---|---|
| Weights written once, read many times (7,424 words over the bus, never during inference) | **Good** | Flash endurance and slow programming do not matter |
| Exact integers (int8 weights, 1–24-bit inputs, 48-bit sums) | **Good, conditional** | Exact as long as every sensed bit is right (§5.3) |
| Fixed timing (pass every D = max(8, b) cycles, done at D + 5) | **Good, conditional** | Holds if the macro's read latency is fixed. The paper's space compression (and zero-input skipping, which it mentions) make latency depend on the data; its SA mask does not |
| Bit-serial input applied to resident weights: 64 rows × 128 weight bits per cycle | **Poor** | A flash array has no logic beside each cell. Each weight bit used must be sensed, or latched after sensing |
| Tile order: position outside, tile inside (4 tiles rotate every pass; 2,501 passes per inference, about 71 front-end passes per hop [M]) | **Poor** | Good for activations (one vector feeds 4 passes), but the worst case for sensing: every pass needs a new tile |
| Small model: 29 tiles, 237,568 bits (0.24 Mb) | **Poor for density** | Fits easily in SRAM. A flash macro's fixed periphery (pumps, high-voltage decoders) dominates at this size |
| Clock 4.096 MHz (244 ns per cycle) | **Good** | A 6–26 ns flash read fits in a cycle; speed is not the limit, width is (§5.2) |

## 5. The seven questions

### 5.1 How does the paper's architecture differ from HopCIM?

| | Hu et al. (DNV-CIM) | HopCIM |
|---|---|---|
| Memory | 40-nm 2T SONOS NOR, 8 Mb, one bit per cell | SRAM-style tiles (modelled at 28 nm, block RAM on the FPGA), 0.24 Mb |
| Stored | Precomputed products, 4 per 4-bit weight, zeros compressed | The int8 weights themselves |
| Multiply | Lookup: input → wordline; sense amplifier → product | Bit-serial: one input bit AND 8,192 weight bits per cycle, then adder trees |
| Precision | 4 b × 4 b | 8 b × 1–24 b, exact 48-bit sums |
| Work per step | 16 products per read (128 amplifiers) | 1,024 MACs (64 × 16) per input bit |
| Dataflow | Input-stationary along a wordline, accumulated along the bitline | Weight-stationary tiles, 4 tiles rotate per position |
| Sparsity | Zero weights masked or removed; skipping zero inputs is mentioned (Sec. 3) | None in the engine, by design (fixed timing) |
| Evidence | SPICE + software accuracy | RTL, formal proof, FPGA board; energy [E] |

### 5.2 Is HopCIM's dataflow compatible? Five ways to attach digital flash

Sensing energy per weight bit: 0.068–0.30 pJ [A]. The low end is the paper's own continuous-mode
amplifier, 5.7–17.2 µA × 1.1 V × 10.9 ns. The high end is its single read, close to Renesas' 0.22 pJ/bit
product flash. Bit counts come from HopCIM's counters [M]; "per decision" is one network run plus 16 hops
of front end.

| Style | What is sensed | Mbit per decision | Power at U [A] | × HopCIM's 13.58 µW |
|---|---|---:|---:|---:|
| A. In-array AND (input bit on the wordline) | Every weight bit × every input bit | 338.5 | 72–317 µW | 5.3–23 |
| B. In-array lookup (paper style; 4-bit input chunks, 12-bit products) | 36 bits per MAC; 6× storage | 162.4 | 35–152 µW | 2.5–11 |
| C. Read the tile into a latch every pass, compute with HopCIM's logic | 8,192 bits per pass | 29.9 | 6.3–28 µW | 0.5–2.1 |
| D. Read each tile once per inference (front-end tiles once per hop) into a 4-tile SRAM buffer | 29 tiles | 1.22 | 0.26–1.1 µW | 0.02–0.08 |
| E. Reload all 29 SRAM tiles once per decision (earlier review) | 29 tiles | 0.24 | 0.05–0.22 µW + SRAM writes | ≤ 0.02 |

- Even if 90 % of input bits were skipped as zero, A would cost 7–30× HopCIM's array plus tile-select
  energy per inference.
- A–C leave out wordline drivers, decoders and the flash macro's standby, so they understate the flash side.

**Answer:**
- HopCIM is compatible with digital flash only as a weight store (D, E).
- Any style that senses flash during compute (A–C) breaks HopCIM's energy budget, because HopCIM's
  efficiency comes from *not* reading its weights.
- Style C also needs width: to keep the longest run inside a 20-ms hop, it must read **≥ 4,096 bits per
  cycle**, or ≥ 1,024 with a double-buffered latch [A].
  - The paper's macro reads 128.
  - One 8,192-bit latch is about 49,000 gate equivalents (GE), 4× the whole depthwise unit.

### 5.3 Can we keep the digital logic, the sequencer and bit-exact int8?

- **Logic and sequencer: yes**, in styles C–E. The adder trees, accumulators, requantisation, X banks and
  sequencer stay as they are. In A and B the engine's core is replaced (sensing, or a lookup decoder).
- **Timing: yes if the read latency is fixed.** The cycle formula's constants change (load cycles, read
  latency). The method does not change.
- **Bit-exact int8: conditionally.** Exact means every sensed bit is right. That becomes a *rate*, not a
  proof. In C, 2.9 × 10¹⁵ bits are sensed per year at U [A]. At an assumed raw error rate of 10⁻¹², that is
  about 2,900 wrong bits a year; at 10⁻¹⁵, about 3.
  - No raw error rate for SLC NOR read inside a CIM array was found.
  - Error-correcting codes can cover C–E, whose reads are stored words. They cannot cover A, whose sensed
    bits are products.
  - In fairness, SRAM is not error-free either (soft errors). The difference is size and the extra flash
    mechanisms: retention, read disturb and temperature.

### 5.4 Can we model the flash in RTL and verify by simulation? The three levels

| Level | What it covers | Feasible for you now? | What it cannot show |
|---|---|---|---|
| **1. Digital architecture and functional verification** (RTL, formal, FPGA) | A behavioural macro: array, fixed read latency and width, program/erase/verify modes with modelled durations, injected stuck or flipped bits. HopCIM's bit-exact benches and a re-run of the cycle proof with the macro as a fixed-latency black box | **Yes**, with existing tools; the FPGA's block RAM stands in for the array | Whether any stored or sensed bit is actually right; energy; area |
| **2. Memory macro implementation** | Cell, sense amplifier and reference, decoders, high-voltage program/erase path and pumps, wide read port, error correction, layout | **No**: needs a flash-capable PDK. Foundry eFlash IP is usually a closed block with a 64–128-bit port; styles A–C need a custom array. SKY130 SONOS (130 nm, open) could be a learning step | System behaviour; silicon variation |
| **3. Physical and circuit validation** | SPICE Monte Carlo of sense margin over beginning- and end-of-life cell distributions and temperature; then silicon: retention bake, endurance, read disturb (C reads each network tile about 119 times per inference), measured error rate and power | **No**: needs level 2 and a tape-out | Nothing further: this is what "bit-exact on flash" finally rests on |

Your hypothesis is right about level 1, and that is valuable: functional correctness *given correct bits*
is fully checkable by RTL simulation and even proof. But "fully digital" means each cell's read is turned
into a 0 or 1. The read itself is still an analog current comparison. The hard part moves to levels 2–3,
which RTL simulation does not reach.

### 5.5 What would have to change (described, not designed)

1. **Weight path:** the bus writes (`w_we`) are replaced by a program/erase/verify controller. Its run time
   depends on the device, so it must stay outside the proved inference window.
2. **Macro interface:**
   - a fixed read latency L and width W;
   - for C, a tile latch (49,000 GE, double-buffered about 98,000);
   - for D, a load phase per layer (deterministic, so it fits the formula).
3. **Dataflow (C, D):** to stop re-sensing every pass, the loop order would turn tile-outer. That needs a
   vector gather per pass instead of one per position: 4× the activation reads in pointwise layers. Fewer
   weight reads are paid for with more activation reads.
4. **Reliability:** error correction on reads (fixed latency), a refresh or scrub policy, and a stated error
   budget.
5. **Sparsity tricks from the paper:** only the SA mask keeps timing fixed. Space compression and zero-input
   skipping would make cycle counts depend on the data, which is what HopCIM's main claim excludes.

### 5.6 Can HopCIM exploit non-volatility, density, standby and permanent residency?

| Advantage | For HopCIM | Size |
|---|---|---|
| Permanent residency, zero standby | Yes, as a weight store (D, E). The always-powered weight SRAM is the only thing it removes | ≤ 2.47 µW, **18 %** at U [E]; 1.0–1.9 µW (7–14 %) for D after its sensing, before flash standby [A] |
| Non-volatility and instant-on | Yes: no boot-time weight load. HopCIM never powers its weights off, so this saves nothing at U today | Reload from a 128-bit port ≈ 1,856 cycles = 0.45 ms [A]; MRAM silicon shows 0.43 ms wake-to-response [D5] |
| Density | No: the model is 0.24 Mb | Even a zero-area cell gives back ≤ 0.042 mm² [E]; lookup tables (6×) and latches go the other way |
| Endurance, programming time | Not limiting (written once) | — |

### 5.7 Is there a meaningful energy, performance or area advantage?

- **Energy: no.**
  - Per 1-bit × 1-bit product, HopCIM's array plus tile select is **1.01 fJ** [E, 28 nm]. Taken at face
    value, the paper gives 1.66 fJ (75.18 TOPS/W) or 3.13 fJ (39.9) [P, 40 nm]. Rebuilt from its own sense
    currents, 23–107 fJ [A].
  - At system level, only D/E avoid a net loss, and they save at most 7–14 %.
- **Performance: irrelevant.** The network uses about 5 % of the time between decisions at U, and flash reads
  are fast enough. Read *width* is the constraint for C.
- **Area: no.** The prize is at most 0.042 mm². A small flash macro's fixed periphery, the lookup tables or
  the latches each cost more than that, and roughly five extra masks come with the process.

## 6. The hypothesis, judged claim by claim

| Your claim | Judgement |
|---|---|
| "Computation is performed using digital logic" | True for C–E, partly for A–B: products are integers, but every bit is still sensed by an analog comparison |
| "Preserve bit-exact arithmetic" | True as arithmetic. Exact *results* hold with a probability set by the raw error rate and error correction, measured only at level 3 |
| "Verify functional correctness through RTL simulation" | True at level 1, and even provable. Not true for the stored bits |
| "Less complicated to integrate and verify" | **Than analog flash: yes, clearly. Than HopCIM today: no.** It adds a controller, a reliability condition and a custom macro |

**Analog limits that do not carry over to digital flash** (you were right not to transfer them):
- ADC energy and area;
- multi-level precision;
- current-sum nonlinearity and IR drop;
- gain drift with temperature;
- analog accuracy loss.

**What does carry over, or is new:**
- process access (eFlash at ≤ 28 nm is scarce);
- programming time and endurance (not limiting here);
- retention and read disturb (now a margin question, not a precision question);
- **sensing energy per weight bit, which is new and decisive.** Analog CIM shares one conversion among many
  cells; digital pays a sense per bit.

## 7. The key question, revisited for digital flash

**What unique capability could HopCIM exploit?**
- Still the same one: weights held in the array with zero power and no reload. Digital flash adds one thing
  analog could not: it keeps HopCIM's exactness.
- HopCIM can use the capability efficiently only by keeping its SRAM tiles as the compute array and using
  flash as the weight store (D, E). That is not flash CIM. Sensing flash during compute costs more than the
  whole saving.

**Can it become a contribution?**

| Test | Digital flash as HopCIM's weight store |
|---|---|
| Novel | **Weak.** NVM store + digital compute is on silicon (MRAM near-memory macros, a nonvolatile processor); ROM-SRAM and SRAM-RRAM hybrids are published |
| Large enough | **No.** ≤ 18 % at U, 7–14 % for D before flash standby; within the model's ×2 |
| Measurable | **No.** No flash silicon or PDK; levels 2–3 are out of reach. Level 1 would only re-show logic you already proved |
| Feasible by ICCAD 2027 | **No** for a macro. **Yes** for a level-1 generality result (§8, item 3) |
| Publishable as a lead | **No** |

## 8. Recommendations (strength first)

1. **Keep digital SRAM as HopCIM's CIM.** No pivot. The numbers in §5 come from HopCIM's own counters and
   do not depend on how good the flash is: sensing weights during compute costs more than retention leakage.
2. **Correct the earlier review's framing.** "Precision is decisive" is about analog flash. For digital
   flash, sensing energy and macro access decide. (A pointer has been added at the top of
   NORFLASH_REVIEW.md.)
3. **A strength for the paper you already have (optional, later, only with your approval):**
   - The cycle formula is proved for a fixed-latency macro. A small level-1 extension would re-prove it
     with the macro's read latency and load phase as parameters.
   - That would show the method covers NVM-backed digital CIM (flash, MRAM) unchanged.
   - It is a generality claim, measurable with your tools. It is not a NOR-flash contribution.
   - In the paper it fits as one discussion paragraph plus the 18 % ceiling.
4. **Thesis, not paper:** extend the earlier "retention vs reload vs NVM" section with styles C–E above,
   computed from the proved schedule. It is quantitative and honest about what it cannot measure.
5. **At the advisor/TSRI meeting:** ask whether any flash, SONOS or MRAM process with a usable PDK is
   available.
   - Without one, levels 2–3 are impossible, and any flash claim stays a simulation, as the paper's does.
   - SKY130 SONOS is an open place to learn levels 2–3, at 130 nm.

## 9. Certainty of the main conclusions

| Conclusion | Certainty | Why |
|---|---|---|
| Sensing flash during compute costs more than HopCIM saves | **Moderate–high** | Pass counts [M]; sensing energy varies 4× [A] but the margin is 0.5–23× total power; consistent with MRAM macros naming weight re-reads as their first problem [D3, D4] |
| Ceiling of the saving is 18 % at U | Moderate | One model [E], about ×2 uncertain |
| The paper's efficiency figure | Very low | Simulation, one group, unreconstructable accounting, versions differ 1.9× |
| Digital NVM can be exact on silicon | Moderate | MRAM near-memory chips [D3–D6], one main group; not flash |
| Raw error rate of SLC NOR inside CIM | Unknown | Not found |

## 10. Reproduce

`python3 -I digital_bounds.py` (standard library). Its inputs are listed at the top with their labels. The
pass and bit-cycle counts come from `model/energy_counts_cim_d4.log` (150 hops, 101 decisions, all correct).

## 11. Limits of this review

- Only abstracts were read, except for Hu 2023 (full text). Semantic Scholar was not retried, and IEEE
  Xplore was not searched.
- My energy rebuild assumes 1.1 V and that energy = current × supply × read time. The paper may count
  differently.
- Styles A–E are sketches for counting sensed bits, not designs.
- No raw flash error rate, eFlash cell area or periphery fraction was found. The error-rate table is a
  sensitivity table, not a prediction.

## References

| Id | Reference | Read |
|---|---|---|
| D1 | H. Hu et al., "Simulation of a Fully Digital Computing-in-Memory for Non-Volatile Memory for AI Edge Applications," *Micromachines* 14(6):1175, 2023. [doi:10.3390/mi14061175](https://doi.org/10.3390/mi14061175) | full text |
| D2 | H. Hu et al., "A 40-nm SONOS Digital CIM Using Simplified LUT Multiplier and Continuous Sample-Hold Sense Amplifier for AI Edge Inference," *IEEE TVLSI*, 2023. [doi:10.1109/TVLSI.2023.3305530](https://doi.org/10.1109/TVLSI.2023.3305530) | abstract |
| D3 | Y.-C. Chiu et al., "A 22nm 8Mb STT-MRAM Near-Memory-Computing Macro with 8b-Precision and 46.4–160.1TOPS/W for Edge-AI Devices," ISSCC 2023. [doi:10.1109/ISSCC42615.2023.10067563](https://doi.org/10.1109/ISSCC42615.2023.10067563) | abstract |
| D4 | D.-Q. You et al., "An 8b-Precision 8-Mb STT-MRAM Near-Memory-Compute Macro Using Weight-Feature and Input-Sparsity Aware Schemes…," *IEEE JSSC*, 2023. [doi:10.1109/JSSC.2023.3324335](https://doi.org/10.1109/JSSC.2023.3324335) | abstract |
| D5 | D.-Q. You et al., "A 22nm Nonvolatile AI-Edge Processor with 21.4TFLOPS/W using 47.25Mb Lossless-Compressed-Computing STT-MRAM Near-Memory-Compute Macro," VLSI 2024. [doi:10.1109/VLSITechnologyandCir46783.2024.10631408](https://doi.org/10.1109/VLSITechnologyandCir46783.2024.10631408) | abstract |
| D6 | J. Zhang et al., "A 1–8 b Reconfigurable 64 Mb STT-MRAM Near-Memory Computing Macro…," *IEEE TCAS-II*, 2025. [doi:10.1109/TCSII.2025.3624565](https://doi.org/10.1109/TCSII.2025.3624565) | abstract |
| D7 | H.-T. Lue et al., "Prospects of Computing in or Near Flash Memories," IEDM 2024. [doi:10.1109/IEDM50854.2024.10873502](https://doi.org/10.1109/IEDM50854.2024.10873502) | abstract |
| D8 | J. Park et al., "Flash-Cosmos: In-Flash Bulk Bitwise Operations Using Inherent Computation Capability of NAND Flash Memory," MICRO 2022. [doi:10.1109/MICRO56248.2022.00069](https://doi.org/10.1109/MICRO56248.2022.00069) | abstract |
| D9 | P. Miller, U. R. Karpuzcu, "PRIM: Energy- and Endurance-Aware Compiler Optimization for Digital Compute in Non-volatile Memory," arXiv:2610.17167, 2026 | abstract |
| D10 | X. Du et al., "ROM-SRAM hybrid compute-in-memory for edge AI," *J. Supercomputing*, 2025. [doi:10.1007/s11227-025-08080-2](https://doi.org/10.1007/s11227-025-08080-2) | abstract |
| D11 | M. A. Rios et al., "Running Efficiently CNNs on the Edge Thanks to Hybrid SRAM-RRAM In-Memory Computing," DATE 2021. [doi:10.23919/DATE51398.2021.9474233](https://doi.org/10.23919/DATE51398.2021.9474233) | abstract |
| D12 | M. R. Mahmoodi, D. Strukov, "An Ultra-Low Energy Internally Analog, Externally Digital Vector-Matrix Multiplier Based on NOR Flash Memory Technology," DAC 2018. [doi:10.1109/DAC.2018.8465804](https://doi.org/10.1109/DAC.2018.8465804) | title |
| D13 | S. Kim et al., "A Dual-Programmable 2M NOR Flash Architecture for Energy-Efficient In-Memory Computing," *Adv. Sci.*, 2026. [doi:10.1002/advs.77797](https://doi.org/10.1002/advs.77797) | abstract |
| D14 | Y. Cheng et al., "A 319.3 TOPS/W … 55 nm high-density multi-level NOR-flash array…," *Jpn. J. Appl. Phys.*, 2026. [doi:10.35848/1347-4065/ae4be6](https://doi.org/10.35848/1347-4065/ae4be6) | abstract |
| D15 | H. Li et al., "A lossless and fully parallel spintronic compute-in-memory macro for AI chips," *Nat. Electron.*, 2025. [doi:10.1038/s41928-025-01479-y](https://doi.org/10.1038/s41928-025-01479-y) | title |
| D16 | X. Gu et al., "An area-efficient and process-variable insensitive readout circuit for CIM based on NOR flash," *Microelectron. J.*, 2025. [doi:10.1016/j.mejo.2025.106598](https://doi.org/10.1016/j.mejo.2025.106598) | title |
| D17 | Kang et al., ASP-DAC 2025 (RISC-V + eFlash CIM for KWS). [doi:10.1145/3658617.3697697](https://doi.org/10.1145/3658617.3697697) | earlier review |
| D18 | Infineon, "Embedded Flash IP Solutions" (2T SONOS; 1.5T eCT at 40 nm). [infineon.com](https://infineon.com/cms/en/product/memories/embedded-flash-ip-solutions) | web |
| D19 | Design & Reuse, "Cypress licenses 40nm embedded flash IP to UMC" (about five extra masks). [design-reuse.com](https://www.design-reuse.com/news/36353/cypress-umc-40nm-flash-ip.html) | web |
| D20 | SkyWater SKY130 PDK, SONOS cells documentation. [fossee mirror](https://static.fossee.in/esim/skywater-pdk/docs/rules/device-details/special_sonosfet/index.rst) | web |
| D21 | I. Kouznetsov (Cypress), Flash Memory Summit 2017, S304A (40-nm eCT 1.5T, SONOS 2T). [PDF](https://old.flashmemorysummit.com/English/Collaterals/Proceedings/2017/20170810_S304A_Kouznetsov.pdf) | web snippet |
| — | Renesas 0.22 pJ/bit eFlash read; WITINMEM; nvSRAM-CIM; HopCIM energy sources | see [NORFLASH_REVIEW.md](NORFLASH_REVIEW.md) |

# NOR-flash compute-in-memory and HopCIM: a literature review and appraisal

> **2026-12-26 note.** This review mostly judges *analog* flash CIM. For *fully digital* flash CIM (Hu et al. 2023) see [DIGITAL_NOR_REVIEW.md](DIGITAL_NOR_REVIEW.md): there the precision limit goes away, and sensing energy per weight bit and macro access take its place. The verdict (no pivot) is unchanged.

Date: 2026-12-25. Scope: the existing HopCIM design (default D4 with the depthwise unit, and the domains-only
variant of HopCIM-AP). Nothing was redesigned or built for this review.

Evidence labels: **[M]** measured on HopCIM's RTL or board, **[E]** HopCIM's 28-nm energy model (about ×2
uncertainty; `docs/ENERGY_ESTIMATE.md`), **[A]** a back-of-envelope estimate made for this review, with its
assumption stated (`norflash_bounds.py`, output in `norflash_bounds.log`). Numbers from papers are the
authors' own, taken from abstracts, product pages or press; **no full text was read** (§8).

## 1. Short answer

1. **The dataflow is compatible; the main claim is not.** HopCIM keeps weights still, writes them once, feeds
   inputs one bit at a time and keeps all frequently written data in separate SRAM. That suits NOR flash well.
   But NOR-flash CIM computes by adding cell currents and reading them with ADCs. Its results are approximate.
   HopCIM's paper rests on exact results and exactly predicted, proved cycles. The cycle proof could survive a
   flash macro with a fixed pipeline; bit-exact outputs would not, except under conditions (§4.4) that remove
   most of analog flash's advantage.
2. **The one thing NOR flash offers that HopCIM cannot do efficiently today** is keeping the weights inside the
   compute array at zero power. Today the weight SRAM of the 29 tiles stays powered (**2.47 µW [E]**), or would
   have to be reloaded (7,424 bus writes, 5–11 ms, 0.12–1.2 µJ per wake [A]).
3. **That gain is small for this workload.** At one decision per 320 ms (U), the weight cells are **18 %** of
   the domains-only power (2.47 of 13.58 µW [E]). That is the ceiling if flash cost nothing extra. Against
   SRAM on silicon numbers (7.4 pW/bit) it is 13 %; against an SRAM retention mode, 2–6 % [A]. All of these are
   inside the energy model's own uncertainty.
4. **Compute efficiency, speed and area do not help.** The CIM array and tile selection are 0.58 µW at U
   (4.3 % [E]); speed is not a limit (the network takes 5 % of the time at U); weight cells are about
   0.04 mm² [E].
5. **The idea is not new.** Zero-standby NVM CIM is the stated motivation of many papers. A commercial
   RISC-V + NOR-flash CIM voice chip exists (WITINMEM WTM2101, reported to power its flash CIM down when idle).
   A RISC-V + eFlash CIM keyword-spotting accelerator was published at ASP-DAC 2025.
6. **Recommendation:** do not move HopCIM to NOR flash, and do not make it a contribution. It is not
   measurable here (no flash silicon, no power switches on the FPGA), its gain is within the model's error, and
   it would weaken the exactness claim. Two small uses are worth keeping (§6).

## 2. HopCIM as it is

| Feature | What HopCIM does | What it means for NOR flash |
|---|---|---|
| Weight storage | 64 × 16 int8 per tile, 1 KiB; 29 tiles in the model after the depthwise unit (69 minus the 40 depthwise tiles; network and MFCC), 237,568 bits; depthwise weights in the unit's own 512 × 56-bit store | Small: 29 KiB. NOR's density matters at MB scale (Mythic holds 80 M weights) |
| Writes to weights | Loaded once by the CPU over the bus at boot; never rewritten during inference | Suits flash: endurance and slow programming are not stressed |
| Compute | Bit-serial: an input of b bits takes D = max(8, b) cycles; 8 rows × 16 columns per cycle; 48-bit exact sums | Bit-serial word-line inputs are the usual flash scheme. 8 rows per read is a small, flash-friendly number for exactness (§4.4) |
| Inputs | 9-bit network inputs; 14-bit DCT inputs in the MFCC path, every 20-ms hop | 14 input planes per DCT pass; every plane needs exact column reads |
| Tiles | One tile active per pass; 16 tiles share adder trees per macro in the model | Maps to flash arrays sharing ADCs; "tile select" becomes high-voltage word-line switching |
| Frequently written data | Activation SRAM, FEAT ring, raw-sample ring, requantisation pipeline, X banks; written every hop | Must stay SRAM or flip-flops: at 50 writes per second, 10^5 cycles last about 30 minutes |
| Reuse | Weight-stationary; inputs reused across 16 columns; activation reuse studied | Weight-stationary is the flash case |
| Timing | Every pass, layer and network takes a fixed, proved number of cycles; network 67,788 cycles, longest run 72,505 | Survives any macro with a fixed latency; breaks if a flash macro's ADC timing depends on the data |
| Power management | HopCIM-AP domains gate the CIM logic, sequencer, activation SRAM and depthwise unit; the weight SRAM is never gated | The weight SRAM is the only block that cannot be switched off. NOR removes exactly this block |

Where the power goes at U (domains-only, baseline variant [E]): weight cells 2.47 µW, CIM logic 0.79 µW after
gating, and the rest in the other SRAM, digital logic and per-hop work.

## 3. What the literature shows

**Search.** OpenAlex (8 queries), Crossref (7), arXiv (1) and web search, 2026-12-25; Semantic Scholar refused
every query (HTTP 429, no key). Every query, its count and the saved result are in `QUERY_LOG.tsv` and `raw/`.
IEEE Xplore was not searched. 36 sources are used (`sources.csv`).

### 3.1 Devices and macros: analog, precise only with care

- **How it works.** Floating-gate (or charge-trap) cells set to analog levels; inputs on word lines; column
  currents summed and converted. This is the common scheme in the Strukov–Likharev line [S1–S4], Peking
  University [S6, S7] and SST memBrain [S26].
- **Precision.** Commercial 55-nm cells were tuned to "sub-1 %"; the multiplier reached "~2 % precision", with
  "sub-3 % temperature drift" from 25 to 85 °C in a differential design [S3]. Program accuracy and random
  telegraph noise limit how far NOR cells can shrink for this use [S5]. Threshold-voltage drift needs a
  compensation scheme [S17]. Cell variation trades against on-current and so against power [S18]. Retention loss
  in single-poly analog cells is still being studied [S34].
- **Results with approximate outputs.** A 180-nm prototype: MNIST 94.65 % (96.2 % in simulation), < 1 µs and
  ~20 nJ per pattern [S1]. A 40-nm, 1-Mb multi-level design: 35.6 TOPS/W at 4 bits (modelled) [S9]. Macronix
  argues for "modest 4-level" cells rather than many levels, for accuracy [S15].
- **Zero standby current** is the advantage stated first for embedded flash in CIM [S16].

### 3.2 Systems and products

- **Mythic M1076:** 76 analog tiles with flash and ADCs, up to 80 M weights, up to 25 TOPS in 3–4 W (vendor
  figures) [S14].
- **SST memBrain** (SuperFlash ESF3): one cell per weight, "256 levels"; 0.3 pJ per MAC including converters,
  from a 2019 vendor talk [S26].
- **WITINMEM WTM2101:** a voice chip with NOR-flash CIM (memBrain) and a RISC-V core, in volume production
  since 2022. It is reported to use the flash's non-volatility to power the CIM macros down when idle, and to
  run keyword spotting at sub-mA current. These are press and vendor claims [S25].
- **Academic SoCs:** a flash in-memory computing SoC for voice: 7 bits per cell, > 10 TOPS/W, ~95 % keyword
  accuracy [S8]. An 8-Mb, 55-nm NOR-flash CIM SoC: 0.16 TOPS at 21.4 mW (7.48 TOPS/W) [S12].
- **Closest to HopCIM's system:** RISC-V-controlled vector units plus eFlash CIM arrays for keyword spotting,
  ASP-DAC 2025 (binary layers on flash, depthwise in floating point) [S10]. There is also a bit- and
  cycle-accurate simulator for eFlash CIM accelerators [S11].

### 3.3 Keyword spotting on other non-volatile CIM

PCM always-on accelerator for keyword spotting and visual wake words, with noise-aware training; 0.8 % accuracy
loss after 24 h of drift [S19]. FeFET streaming keyword spotting, 1.65 µJ per decision (simulated) [S20].
ReRAM LSTMs for keyword spotting [S36]. **Non-volatile CIM for always-on keyword spotting is an active, crowded
area.**

### 3.4 The technology

Embedded flash stops at about 28 nm (planar). Below that it is hard to combine with high-k metal gates and
FinFETs, and foundries offer MRAM or RRAM instead [S24]. A 28-nm embedded flash macro exists for automotive
[S23]. The analog-CIM flash work found here is at 180, 65, 55 and 40 nm. WTM2101 is reported at 40 nm.
HopCIM's model is 28-nm logic.

### 3.5 Zero standby and gating: prior art

- Non-volatile SRAM-CIM restores weights from ReRAM without DC power (TL-nvSRAM-CIM, 28 nm, simulated) [S22].
- A ferroelectric capacitor CIM macro draws dynamic power only [S21].
- Non-volatile processors for normally-off computing are a whole field [S30].
- Compiler-generated power-gating schedules for DNN accelerators: within 0.68 % of an exact optimum, up to
  37 % energy saved [S29].

**So "weights kept at zero power, plus gating driven by a schedule" is not new.**

## 4. The questions

### 4.1 Is HopCIM compatible with NOR-flash CIM?

**Its dataflow is; its claim is not.** Weight-stationary, write-once, bit-serial and one-tile-per-pass all map
onto NOR flash, and the write-heavy data are already separate. The conflict is exactness: HopCIM's results are
bit-equal to TFLite and its cycles are proved for every legal input. Analog flash would keep the cycles (if
latency is fixed) but not the values.

### 4.2 What fits and what does not

- **Fits:**
  - weights written once;
  - bit-serial inputs;
  - small row groups (8 rows per read);
  - activations kept out of the weight array;
  - a fixed-latency contract that any macro could meet;
  - power domains already in place (HopCIM-AP).
- **Does not fit:**
  - **Exactness**, which is the lead claim.
  - **14-bit DCT inputs every hop:** many exact reads per pass.
  - **A small model (29 KiB):** density does not pay.
  - **28-nm logic**, at or past the end of embedded flash.
  - **Fast tile switching (one tile per pass):** high-voltage word-line switching per pass.

### 4.3 Can HopCIM use NOR flash's advantages?

| Advantage | Can HopCIM use it? | Size at U [E] or [A] |
|---|---|---|
| Non-volatility, weight residency | Yes: gate the weight arrays with the other domains; no reload | ≤ 2.47 µW = 18 % of domains-only; 13 % against silicon SRAM leakage; 2–6 % against an SRAM retention mode (3–10× lower, assumed) |
| Low standby power | Same lever as above; peripheral wake-up costs are extra (charge pumps: a 20-µs class wake in MCU flash [S28] = 82 cycles at 4.096 MHz, against HopCIM-AP's 64-cycle lead) | Included above as a ceiling |
| Density | Little: 29 KiB. At 55 nm an analog cell is 0.33 µm² [S3]. Per exact (single-level) bit, that is 1.9× the model's 0.177 µm² SRAM bit; per 8-bit analog weight it is 4× denser | Weight cells ≈ 0.04 mm² [E]: under 0.03 mm² to gain, before the high-voltage periphery |
| Compute efficiency | Little: Amdahl | Array + tile select 0.58 µW = 4.3 % at U |

**Reload instead of retention** (SRAM off, weights copied back from non-volatile storage) [A]:
- 7,424 words at 3–6 cycles each is 22–45 k cycles, 5–11 ms. That fits in the hop before a decision.
- At 0.5–5 pJ per bit moved, a reload costs 0.12–1.2 µJ. Break-even idle time against keeping 2.47 µW is
  48–481 ms.
- At U (320 ms) reloading every decision costs 0.37–3.7 µW, about the same as retention.
- **NOR's unique advantage over SRAM therefore lies in a narrow band:**
  - idle gaps from tens of ms to about half a second, where neither retention nor reloading is cheap;
  - the energy and 5–11 ms of each reload.
- With long idle gaps (seconds, for example behind a voice-activity detector), reloading already captures
  most of the saving.

### 4.4 Limits of NOR flash

- **Endurance (10^4–10^5 cycles):** no effect on keyword spotting, since the weights are written once. It
  matters for running several networks: HopCIM runs five networks on one bitstream by reloading tiles. With
  flash they would all have to be resident.
- **Programming time:** program-and-verify takes µs–ms per word, and longer for analog tuning. It is a one-time,
  factory or update-time cost. The CPU's weight-write path would become a slow program/verify controller.
- **Precision:** this is the decisive limit. Model [A]:
  - **Assumptions:** single-level cells, k rows per read, independent cell noise σ, a wrong read when the noise
    exceeds half a step.
  - **Read counts:** HopCIM's DS-CNN needs 23.0 M column reads per inference at k = 8, and 2.9 M at k = 64.
  - **Allowed noise:** for fewer than one wrong read per year at U, σ must be ≤ 2.2 % at k = 8 and ≤ 0.76 %
    at k = 64.
  - **Against the literature:** the best result found, ~2 % precision with tuning [S3], sits at the edge for
    k = 8 and fails for k = 64.
  - **What the model leaves out:** temperature drift is correlated, not random. 3 % at k = 64 is about 2 steps,
    so it needs calibration. Random telegraph noise and retention loss are not counted [S5, S34].
- **The cost of staying exact:** few rows per read means many ADC conversions. At a Walden figure of merit of
  0.5–2 fJ per step, the conversions alone cost 0.18–0.74 µJ per inference [A]. That is 1–4× HopCIM's array
  plus tile select (186 nJ [E]), so an exact flash array would not save compute energy.
- **Analog flash pays off only when it gives up exactness:** multi-level cells, many rows at once and coarse
  ADCs, with noise-aware training [S19].

### 4.5 What would have to change (described, not designed)

- **The macro:**
  - a NOR array with word-line drivers for bit-serial inputs;
  - per-column sensing or ADCs, with shift-add over weight bits;
  - charge pumps and a program/verify controller;
  - reference and calibration cells, and temperature compensation.
- **The engine contract:** a new D and pipeline latency. These stay fixed, so the flow and the proof would be
  re-derived for the new numbers, not replaced. Any data-dependent ADC (for example, skipping conversions on
  some inputs [S21]) would break the data-independent timing.
- **Exactness:** either give it up (noise-aware training, a new accuracy story) or keep k ≤ 8 with calibration
  and periodic re-verification.
- **Power:** a weight-array domain and a longer wake lead for the pumps and references.
- **Process:** an embedded-flash process (28–40 nm), with extra masks, instead of 28-nm logic. No access is
  known (TSRI unknown).
- **Unchanged:** activations, rings, X banks, the depthwise unit and the sequencers.

### 4.6 Power, performance, area: is there a meaningful advantage?

**Power:**
- At most 18 % at U against today's always-on weight SRAM [E], and 2–13 % against better SRAM baselines [A].
- Less at faster decision rates: at 40 ms, the weight cells are 2.47 of 50.28 µW (4.9 %) [E].
- Peripheral wake energy and ADC energy are not subtracted.
- **Not meaningful** within ×2 model uncertainty.

**Performance:**
- The network takes 67,788 of 1,310,720 cycles per decision at U (5 %) [M].
- Faster analog compute changes nothing the user sees.

**Area:**
- The weight cells are about 0.04 mm² [E].
- High-voltage periphery and ADCs dominate a 29-KiB flash array.
- **Not meaningful.**

## 5. The key question: a unique capability, and is it a contribution?

**The capability.** Zero-power weight residency inside the compute array. The whole engine, weights included,
can be off between uses and compute again at once, with no reload. HopCIM cannot do this efficiently: its
weight SRAM must stay powered or be reloaded.

| Test | Verdict | Why |
|---|---|---|
| Novel | **No** | Zero standby is the standard motivation of NVM CIM [S16, S19, S21, S22]. A RISC-V + NOR-flash CIM voice chip that powers its CIM down when idle is in production [S25]. RISC-V + eFlash CIM for keyword spotting is published [S10]. Schedule-driven gating is published [S29] |
| Measurable | **No, not here** | No flash silicon or PDK. The FPGA has neither flash nor power switches (as AP9 already noted). Only [E] and [A] |
| Large enough | **No** | ≤ 18 % at U, 2–13 % against realistic SRAM baselines. That is inside the model's ×2 uncertainty and its 0.17–0.60× variant spread |
| Feasible by ICCAD 2027 | **No** | Needs device access, a new macro and a new accuracy story. Analog flash would weaken the lead claim (exactness) |
| Publishable as a lead | **No** | It fails the first three tests |

**The one link to HopCIM's own strength.** The proved schedule gives every tile's busy and idle intervals
exactly, for every legal input, without profiling. With it, the choice between retention, reloading and NVM
residency can be computed exactly for any decision rate and any memory technology. That is a useful,
technology-neutral analysis. It is a section or a thesis chapter, not a paper. Prior work on gating schedules
[S29] would have to be cited.

## 6. Recommendations (strength first)

1. **Keep HopCIM digital SRAM and keep the lead claim** (cycles fixed before RTL and proved for every legal
   input). NOR flash would trade away its strongest property for a gain the model cannot resolve.
2. **Add one paragraph to the paper's discussion:**
   - the timing contract is technology-neutral, so any macro with a fixed latency (SRAM, flash, RRAM, MRAM)
     fits the same flow and proof after re-deriving D and the latency;
   - the bound of §4.3 shows what non-volatile weights could add at U (≤ 18 % [E]).
   This strengthens the generality of the method without a new claim.
3. **Optional, after the paper, for the thesis:** the retention, reload and NVM-residency trade-off of §5,
   computed from the proved schedule. Use [E] and [A] only, with gates written before it is run.
4. **What would change this verdict:**
   - access to embedded-flash (or MRAM/RRAM) silicon through TSRI;
   - models in the MB range, or many networks resident at once;
   - a duty cycle dominated by idle gaps of 0.05–0.5 s.
   Ask about the first at the advisor meeting, alongside the TSRI question already planned.

## 7. Reproduce

`python3 norflash_bounds.py` (standard library only) prints every [A] number above (`norflash_bounds.log`).
The HopCIM inputs are from `model/hopcim_ap.py` (domains-only at U, baseline variant: 13.58 µW, weight cells
2.472 µW) and `docs/DWU_RESULTS.md` R5.

## 8. Limits of this review

- **Abstract-level only.** Device precision, energy and power figures are the authors' or vendors' own; no
  full paper was read, and no figure was checked against its paper.
- **WTM2101 and Mythic figures** are vendor and press claims.
- **Database coverage:** Semantic Scholar refused every query; IEEE Xplore and Google Scholar were not
  searched. Recent ISSCC/VLSI embedded-flash CIM macros may be missing.
- **One reviewer**, no second screening.
- **[A] assumptions** (bus cycles per word, pJ per bit moved, the noise model, the ADC figure of merit and the
  retention-mode reduction) are stated, not measured. The bus-word cost of a weight load was not measured on
  the board.
- **The 7.4 pW/bit value** is a special 8T ULV FD-SOI SRAM, not a 6T foundry macro.

## References

Identity checked against OpenAlex or Crossref metadata unless marked (web).

- [S1] X. Guo, F. Merrikh Bayat, M. Bavandpour, M. Klachko et al., "Fast, energy-efficient, robust, and reproducible mixed-signal neuromorphic classifier based on embedded NOR flash memory technology," IEDM 2017. doi:10.1109/IEDM.2017.8268341
- [S2] F. Merrikh Bayat, X. Guo, H. Om'mani, N. Do et al., "Redesigning commercial floating-gate memory for analog computing applications," ISCAS 2015. doi:10.1109/ISCAS.2015.7169048
- [S3] X. Guo, F. Merrikh Bayat, M. Prezioso, Y. Chen et al., "Temperature-insensitive analog vector-by-matrix multiplier based on 55 nm NOR flash memory cells," CICC 2017. doi:10.1109/CICC.2017.7993628
- [S4] M. R. Mahmoodi, D. B. Strukov, "An ultra-low energy internally analog, externally digital vector-matrix multiplier based on NOR flash memory technology," DAC 2018. doi:10.1109/DAC.2018.8465804
- [S5] G. Malavena, S. Petrò, A. S. Spinelli, C. Monzio Compagnoni, "Impact of program accuracy and random telegraph noise on the performance of a NOR flash-based neuromorphic classifier," ESSDERC 2019. doi:10.1109/ESSDERC.2019.8901751
- [S6] Y. Xiang, P. Huang, R. Han, C. Li et al., "Efficient and robust spike-driven deep convolutional neural networks based on NOR flash computing array," IEEE TED 2020. doi:10.1109/TED.2020.2987439
- [S7] R. Han, P. Huang, Y. Xiang, C. Liu et al., "A novel convolution computing paradigm based on NOR flash array with high computing speed and energy efficiency," IEEE TCAS-I 2019. doi:10.1109/TCSI.2018.2885574
- [S8] L. Zhao, S. Gao, S. Zhang, X. Qiu et al., "Neural network acceleration and voice recognition with a flash-based in-memory computing SoC," AICAS 2021. doi:10.1109/AICAS51828.2021.9458476
- [S9] S. Zeng, Y. Zhang, Z. Zhu, Z. Qin et al., "MLFlash-CIM: Embedded multi-level NOR-flash cell based computing in memory architecture for edge AI devices," AICAS 2021. doi:10.1109/AICAS51828.2021.9458438
- [S10] G. Kang, D. Park, H. Lee, S. Jung et al., "RISC-V driven orchestration of vector processing units and eFlash compute-in-memory arrays for fast and accurate keyword spotting," ASP-DAC 2025. doi:10.1145/3658617.3697697
- [S11] J. Wang, S. Kim, J. Heo, C. S. Park, "eF2lowSim: System-level simulator of eFlash-based compute-in-memory accelerators for convolutional neural networks," DATE 2023. doi:10.23919/DATE56975.2023.10137200
- [S12] J. Jin, C. Zhang, Z. Yu, Y. Zhao et al., "A full-stack, energy-efficient 8-Mb NOR-flash compute-in-memory SoC with on-chip acceleration and end-to-end toolchain for edge AI," Microelectronics J. 2026. doi:10.1016/j.mejo.2026.107181
- [S13] Y. Cheng, Y. Guo, H. Wang, Z. He et al., "A 319.3 TOPS/W high-efficient computing-in-memory engine with 55 nm high-density multi-level NOR-flash array and event-driven neuromorphic architecture," JJAP 2026. doi:10.35848/1347-4065/ae4be6
- [S14] D. Fick, "Analog compute-in-memory for AI edge inference," IEDM 2022, doi:10.1109/IEDM45625.2022.10019367; Mythic M1076 product brief (web): https://mythic.ai/wp-content/uploads/2022/03/M1076-AMP-Product-Brief-v1.0-1.pdf
- [S15] M.-L. Wei, H.-T. Lue, S.-Y. Ho, Y.-P. Lin et al., "Analog computing in memory (CIM) technique for general matrix multiplication (GEMM) to support deep neural network (DNN) and cosine similarity search computing using 3D AND-type NOR flash devices," IEDM 2022. doi:10.1109/IEDM45625.2022.10019495
- [S16] J. Mu, B. Kim, "A 65nm logic-compatible embedded flash memory for in-memory computation of artificial neural networks," ISCAS 2020. doi:10.1109/ISCAS45731.2020.9181104
- [S17] X. Zhang, J. Huang, X. Liu, B. Zhong et al., "An adaptive read control voltage scheme for reliability enhancement of flash-based in-memory computing architecture for neural network," IEEE TDMR 2024. doi:10.1109/TDMR.2024.3429662
- [S18] C.-G. Yook, J. N. Kim, Y. Kim, W. Shim, "Design strategies of 40 nm split-gate NOR flash memory device for low-power compute-in-memory applications," Micromachines 2023. doi:10.3390/mi14091753
- [S19] C. Zhou, F. García-Redondo, J. Büchel, I. Boybat et al., "ML-HW co-design of noise-robust TinyML models and always-on analog compute-in-memory edge accelerator," IEEE Micro 2022. doi:10.1109/MM.2022.3198321
- [S20] Y. Luo, J. P. Vanderhaegen, O. Rybakov, M. Kraemer et al., "A FeFET-based ADC offset robust compute-in-memory architecture for streaming keyword spotting (KWS)," IEEE TETC (2023 online). doi:10.1109/TETC.2023.3345346
- [S21] I. Yeo, W. He, Y.-C. Luo, S. Yu et al., "A dynamic power-only compute-in-memory macro with power-of-two nonlinear SAR ADC for nonvolatile ferroelectric capacitive crossbar array," IEEE SSC-L 2024. doi:10.1109/LSSC.2024.3361011
- [S22] "TL-nvSRAM-CIM: Ultra-high-density three-level ReRAM-assisted computing-in-nvSRAM with DC-power free restore and ternary MAC operations," arXiv:2307.02717 (web; authors not checked)
- [S23] Y. Taito, M. Nakano, H. Okimoto, D. Okada et al., "A 28nm embedded SG-MONOS flash macro for automotive achieving 200MHz read operation and 2.0MB/s write throughput at Tj of 170°C," ISSCC 2015. doi:10.1109/ISSCC.2015.7062961
- [S24] "Embedded flash scaling limits," Semiconductor Engineering (web): https://semiengineering.com/embedded-flash-scaling-limits ; Cadence IEDM embedded-memories summary (web): https://community.cadence.com/cadence_blogs_8/b/breakfast-bytes/posts/iedm-embedded-memories
- [S25] Microchip press release on WITINMEM and memBrain, Feb 2022 (web): https://www.microchip.com/en-us/about/news-releases/corporate/computing-in-memory-innovator-solves-speech-processing-challenge ; eeNews Europe (web): https://www.eenewseurope.com/en/china-startup-witinmem-uses-analog-flash-for-compute-in-memory/
- [S26] SST memBrain products (web): https://www.sst.com/membrain-products ; M. Reiten, Flash Memory Summit 2019 (web): https://old.flashmemorysummit.com/Proceedings2019/08-08-Thursday/20190808_AIML-302-1_Reiten.pdf ; EE Journal (web): https://eejournal.com/article/is-it-a-bird-is-it-a-plane-no-its-superflash-membrain
- [S27] Renesas 65-nm SOTB embedded flash, 0.22 pJ/bit read (web): https://eepower.com/news/embedded-flash-memory-for-energy-harvesting-boasts-read-energy-of-just-0-22pj-bit-at-64-mhz/
- [S28] TI TMS320F2807x technical reference, flash pump sleep and wake (web): https://ti.com/document-viewer/ja-jp/lit/html/SPRUHM9H/GUID-69C0B0E9-0435-4272-905D-CC4D8EF9A7FD
- [S29] PowerFlow-DNN, arXiv:2603.23882 (web); ReGate, arXiv:2508.02536 (web)
- [S30] Y. Liu et al., energy-harvesting non-volatile processors (DAC 2015), found by web search; not checked
- [S31] P. Houshmand, J. Sun, M. Verhelst, "Benchmarking and modeling of analog and digital SRAM in-memory computing architectures," arXiv:2305.18335 (as in ENERGY_ESTIMATE.md)
- [S32] Berkeley data-retention-voltage SRAM work, EECS-2007-74 (web): https://www2.eecs.berkeley.edu/Pubs/TechRpts/2007/EECS-2007-74.html (50× leakage reduction at 90 nm, 85 % at 130 nm, from the search summary)
- [S33] "An 8-T ULV SRAM macro in 28nm FDSOI with 7.4 pW/bit retention power and back-biased-scalable speed/energy trade-off," IEEE S3S 2018 (as in ENERGY_ESTIMATE.md)
- [S34] "Mitigating the impact of retention loss on inference accuracy in 65 nm single-poly floating-gate analog in-memory computing," arXiv:2607.25058 (title only)
- [S35] S. Yu, X. Sun, X. Peng, S. Huang, "Compute-in-memory with emerging nonvolatile-memories: challenges and prospects," CICC 2020. doi:10.1109/CICC48029.2020.9075887 (title only)
- [S36] C. Schaefer, M. Horeni, P. Taheri, S. Joshi, "LSTMs for keyword spotting with ReRAM-based compute-in-memory architectures," ISCAS 2021. doi:10.1109/ISCAS51556.2021.9401295 (title only)

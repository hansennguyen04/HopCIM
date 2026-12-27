# HopCIM under MLPerf® Tiny's own benchmark runner

Status (2026-11-14): both divisions run on the board, performance and accuracy, every reported output checked
against its reference. Closed division (MLPerf's features in): §4. Open division (raw audio in, HopCIM's own
integer MFCC): §5. MLPerf Tiny's published results beside HopCIM's: §8. A public CPU-only baseline, TensorFlow Lite
Micro on the same board, clock, bitstream and runner: §9.

**These are unverified results.** They were measured with MLCommons' public benchmark harness, unchanged, but
were not submitted: only MLCommons members or test partners can submit, and only a review makes a result
verified. Every score from here must carry "unverified" and the footnote *"Result not verified by MLCommons
Association."* A comparison with verified results needs a second footnote: *"Unverified results have not been
through an MLPerf® review and may use measurement methodologies and/or workload implementations that are
inconsistent with the MLPerf specification for verified results."* (MLCommons, MLPerf Results Messaging
Guidelines). The MLPerf name takes ® and the attribution line in a published paper.

## 1. Why

Everything else in this repository was checked against tests and pass criteria written here. This run uses a
harness, inputs, labels and a scoring rule that MLCommons wrote: the runner sends its own 1,000 KWS inputs,
reads the board's answers over the UART and computes top-1 itself. Because HopCIM runs the reference model
bit-exactly, its accuracy must equal the reference model's on those inputs, a number that cannot be tuned.

## 2. Setup

| Item | Value |
|---|---|
| Runner | MLCommons `tiny`, `benchmark/runner/main.py`, commit `4addd0fa` (2026-07-13), unchanged; the runner of record after the summer-2025 round |
| Inputs | EEMBC `energyrunner/datasets/kws01` (commit `cf7c2f26`): 1,000 test inputs, 49 × 10 int8 MFCC each, and `y_labels.csv`; MLPerf Tiny's KWS benchmark (Speech Commands v2, DS-CNN, quality target 90 % top-1) |
| Model | `kws_ref_model.tflite`, sha256 `aeea4368…`, the file in `freeze/MANIFEST.json` |
| System | Nexys A7-100T; X-HEEP with the HopCIM endpoint, baseline S (`xheep_nexys_bscan_cim128ks.bit`, sha256 `971ddb49…`, as frozen); 15.36 MHz |
| Firmware | `sw/applications/hopcim_mlperf` (§3); ELF `hopcim_mlperf_nexys_15m36.elf`, sha256 `d359cf31…` |
| Link | the board's USB UART, 115,200 baud (the reference DUT's rate for these modes); `mlperf/devices_nexys.yaml` |
| Host | `~/venvs/mlperf_tiny`: pyserial 3.5, numpy 2.2.6, scikit-learn 1.7.2, tflite-micro 0.dev20261112231828 |

Not run: energy mode. It needs a power monitor, and FPGA power is not a claim of this work.

## 3. The firmware (`sw/applications/hopcim_mlperf`)

MLCommons' API code is used unchanged: `internally_implemented.cpp` and `api/internally_implemented.h` are
byte-identical copies of `tiny/benchmark/api` (the command parser, `db` loading, `infer N W`, the timestamps).
`api/submitter_implemented.h` is the submitter's file; HopCIM's copy sets the vendor name (`hopcim`), the
model (`kws01`), lets the build set the buffer size, and gives the declarations C linkage. `api_glue.cpp`
gives `main.c` C entry points to the C++ API code. `main.c` implements the `th_` functions:

| Function | What it does | Timed |
|---|---|---|
| `th_final_initialize` | once: the 61 network tiles and the sequencer's parameters (as `hopcim_seq`) | no |
| `th_load_tensor` | the 490 bytes from the `db` buffer into a CPU array, packed in FEAT's word layout (the reference copies them into the model's input tensor) | no |
| `th_infer` | writes the 147 words into the CIM's FEAT memory; starts the layer sequencer; sleeps (WFI) to its interrupt; reads the 12 int8 logits; computes the model's int8 softmax on the CPU (`softmax_s8.c`) | yes |
| `th_results` | the softmax in the reference's own format (`0.ddd`, the dequantised value truncated) | no |
| `th_timestamp` | microseconds from the endpoint's free-running cycle counter (`CYCLES`), extended to 64 bits | — |

Two choices follow the rules rather than convenience:
- **The input copy into the accelerator is timed.** The rules' FAQ does not allow input placed "closer to the
  accelerator" before the timed call, so the FEAT write is inside `th_infer` (843 cycles).
- **The output is the model's, softmax included.** HopCIM's sequencer stops at the fully connected layer
  (the argmax is the same, `NETWORK.md`), but the runner scores the reported vector. `softmax_s8.c` is
  TFLite's reference int8 softmax (`reference/softmax.h`, gemmlowp fixed point), ported line by line; its
  parameters come from the model file as TFLite Micro's `SoftmaxPrepare` computes them
  (`mlperf/softmax_params.py`: multiplier 1,242,899,200, left shift 24, diff_min −124).

X-HEEP's `printf` re-initialises the UART at 9,600 baud on every call, so this firmware never uses it; it drives
the UART itself at 115,200 baud. It never starts the microphone path of the bitstream. An extra command,
`hopcim%`, prints the firmware's own counts (the runner does not use it).

## 4. Results, closed division

**Accuracy** (`mlperf/runs/20261113_234844_a`; the runner's `tests_accuracy.yaml`: each of the 1,000 inputs
downloaded, `infer 1 0`, results):

| | Value |
|---|---|
| Runner's top-1 (`results.txt`) | **90.1 % (unverified)**, AUC 0.995 |
| Board output = TFLite Micro output, int8, exact | **1,000 of 1,000** |
| TFLite Micro's top-1 on the same inputs | 901 / 1,000 = 90.10 % (3 inputs have a tied top score; argmax takes the first, as the runner) |
| Sequencer errors | 0 in 1,000 inferences |

**Performance** (`mlperf/runs/20261113_234723_p`; `mlperf/tests_performance_hopcim.yaml`: the runner's
kws01 script, loop of 5 × (download, `infer N 10`), with N = 2,500 so that every window lasts ≥ 10 s; the
runner's own file has 70, sized for the reference DUT):

| Window (input) | Time for 2,500 inferences | Throughput | Per inference |
|---|---:|---:|---:|
| 1 `Stop` | 12.878 s | 194.127 /s | 5,151 µs |
| 2 `Left` | 12.632 s | 197.902 /s | 5,053 µs |
| 3 `Right` | 12.401 s | 201.604 /s | 4,960 µs |
| 4 `Up` | 12.845 s | 194.627 /s | 5,138 µs |
| 5 `On` | 12.019 s | 207.997 /s | 4,808 µs |
| **Median (runner)** | | **197.902 inferences/s (unverified)** | **5.053 ms** |

All five reported outputs equal TFLite Micro's. The windows differ because the softmax's cost depends on the
logits (inputs whose other classes fall below diff_min skip their exponentials).

**Where the cycles go** (the firmware's own counts, `hopcim_stats.txt` of each run):

| Part of one timed inference, cycles at 15.36 MHz | Performance run (5 inputs, 12,550 inferences) | Accuracy run (1,000 inputs) |
|---|---:|---:|
| Writing the 147 FEAT words | 843 | 843 |
| Layer sequencer, go to interrupt (the whole network, CPU asleep) | **67,908** every time | **67,908** every time |
| Softmax on the CPU (TFLite's reference algorithm, RV32 with 64-bit products) | 4,798 – 10,075 | 1,736 – 10,321 |
| Whole `th_infer` (wall) | 73,734 – 79,011 | 70,672 – 79,257 |
| of which the CPU is awake | 5,891 – 11,168 | 2,829 – 11,414 |

The sequencer's 67,908 cycles are the go-to-interrupt time `hopcim_seq` measures (67,909 there; the 1-cycle
difference is the firmware around the counter reads, not the RTL: the go-to-done count is 67,841).

The softmax is up to 13 % of an inference. All 125 values its exponential can take (diff_min = −124) could be
tabulated once, which would give the same output bits at a fraction of the cycles; this was not done, so the
firmware runs the reference algorithm as written.

**Clock check** (`mlperf/probe.py clock`): the board's microseconds against the host's monotonic clock, a line
fitted through `timestamp%` replies every 10 s: −7 ppm over 120 s (`mlperf/runs/20261114_005116_clock`, after the
open runs) and +2 ppm over 60 s (during development); residuals within 0.01 ms. The MMCM makes 100 MHz × 48 / 5 / 62.5 = 15.36 MHz
exactly, so the times above are true to the board's crystal.

## 5. Open division: raw audio in, HopCIM's own front-end

MLPerf Tiny's KWS open division allows three inputs; one of them is the raw clip (`td_samples`: 16,000 int16
samples, not normalised). With it, the benchmark covers HopCIM's whole pipeline, its integer MFCC included,
which the closed division (reference features in) cannot.

**Inputs.** MLPerf Tiny publishes only the label file for `td_samples` (`kws01-open/td_samples/y_labels.csv`,
the same 1,000 file names as kws01); `make_bin_files.py` writes the clips from TFDS's speech_commands test split,
in an order TFDS sets. `mlperf/make_td_samples.py` finds each clip in the local copy of the same test set
(`speech_commands_test_set_v0.02`, 4,890 clips): it computes MLPerf's own MFCC for every local clip, quantises it
as `make_bin_files.py` does, and matches the 1,000 official kws01 files. 920 match byte for byte; 80 match a
single clip by nearest distance (worst L1 54 over 490 values, the next candidate more than 4 times farther; a
TensorFlow version moves a few truncations), and all 1,000 labels agree. The test set holds 119 pairs of
byte-identical recordings; 49 inputs match such a pair, which gives the same samples either way. The clips are
then written as `make_bin_files.py` writes `td_samples` (`mlperf/td_samples_map.json` lists every match).

**Firmware.** The same app built with `-DHOPCIM_MLPERF_OPEN -DMAX_DB_INPUT_SIZE=32000 -DBAUD=460800u`
(`hopcim_mlperf_open_nexys_15m36.elf`, sha256 `c269d897…`). `th_infer` streams the clip through the hardware as
`hopcim_stream` does: 50 hops of 320 samples from a reset; per hop the CPU writes the samples into the endpoint's
audio ring, the front-end computes the new frame, the window path normalises by the window maximum, and at hop 49
the network runs; then the softmax. The samples stay in the API's `db` buffer (two 32-kB copies do not fit the
data RAM) and are written into the ring inside the timed call. 460,800 baud and the USB serial port's
low-latency flag (`mlperf/usb_latency.py`, set for the run and cleared after) only shorten the transfer of
32 kB per input in 31-byte commands; nothing timed depends on them.

**Reference.** `mlperf/reference_open.py`: `model/mfcc_int.py` (`cim_mfcc_int`) on each clip, the golden network
and `softmax_s8.c`. TFLite Micro run on those integer features gives the same output on all 1,000. Fed to
`model/stream_int.py` as 50 hops from a reset, every clip's window-path features equal `cim_mfcc_int` exactly
(1,000 of 1,000; 8.3 full recomputes per clip on average, as the running maximum grows). Expected top-1:
905 / 1,000 = 90.50 %, against 901 / 1,000 with the reference features.

**Accuracy** (`mlperf/runs/20261113_235808_open_a`; the runner's `tests_accuracy.yaml`):

| | Value |
|---|---|
| Runner's top-1 (`results.txt`) | **90.5 % (unverified)**, AUC 0.995 |
| Board output = expected output (integer MFCC, golden network, softmax), int8, exact | **1,000 of 1,000** |
| Expected top-1 | 905 / 1,000 = 90.50 % (the reference features give 901) |
| Sequencer errors | 0 in 1,000 inferences |
| Decision hop, go to interrupt | 68,170 – 72,682 cycles (more when the window maximum changes at hop 49 and all 49 rows are recomputed) |
| Whole `th_infer` (wall) | 508,564 – 760,031 cycles |

**Performance** (`mlperf/runs/20261113_235625_open_p`; `mlperf/tests_performance_hopcim_open.yaml`, N = 300):

| Window (input) | Time for 300 inferences | Throughput | Per inference |
|---|---:|---:|---:|
| 1 `Stop` | 13.715 s | 21.873 /s | 45.72 ms |
| 2 `Left` | 13.954 s | 21.500 /s | 46.51 ms |
| 3 `Right` | 13.763 s | 21.798 /s | 45.88 ms |
| 4 `Up` | 13.453 s | 22.300 /s | 44.84 ms |
| 5 `On` | 13.874 s | 21.624 /s | 46.25 ms |
| **Median (runner)** | | **21.798 inferences/s (unverified)** | **45.875 ms** |

All five reported outputs equal the expected ones.

| Part of one timed inference (a whole 1-s clip), cycles at 15.36 MHz | Performance run (1,550 inferences) |
|---|---:|
| CPU writing the 16,000 samples into the audio ring | 192,050 |
| Decision hop: window path and network, go to interrupt | 68,170 |
| Softmax | 4,505 – 10,022 |
| Whole `th_infer` (wall) | 688,658 – 714,310 |
| of which the CPU is awake | 214,538 – 220,055 |

This is a whole second of audio processed from scratch, 4.6 % of real time at 15.36 MHz. In HopCIM's own
operation the work is spread over 50 hops of 20 ms and the microphone path writes the samples, not the CPU
(263 CPU-active cycles per hop, `EVALUATION.md` E); the 192,050 cycles of sample writes exist here only because
the benchmark feeds the audio through the CPU.

## 6. How each number is checked

| Check | Tool | Result |
|---|---|---|
| HopCIM's golden network + `softmax_s8.c` (built for the host) against the TFLite Micro interpreter, on all 1,000 official inputs | `mlperf/reference.py` | fully connected output differs on 0, softmax output on 0 |
| Every vector the board reported, decoded back to int8 (the `0.ddd` format is one-to-one), against TFLite Micro's | `mlperf/check_session.py` | 1,000 / 1,000 (accuracy), 5 / 5 (performance) |
| The runner's top-1 recomputed from the board's vectors | `mlperf/check_session.py` | 901 / 1,000 = the runner's 90.1 % |
| Every window ≥ 10 s; the median recomputed | `mlperf/check_session.py` | yes; 197.902 |
| 20 inputs loaded as the runner loads them, then 2,000 back-to-back inferences | `mlperf/probe.py smoke` | 20 / 20 exact; output after 2,000 inferences exact |
| The board's clock | `mlperf/probe.py clock` | −7 ppm (120 s), +2 ppm (60 s) |
| The closed ELF of the runs is the ELF the final source builds | `objcopy -O binary` of both | loadable images identical |
| Open division: HopCIM golden (integer MFCC) + `softmax_s8.c` against TFLite Micro on the same features | `mlperf/reference_open.py` | 0 of 1,000 differ |
| Open division: the window path, hop by hop from a reset, against `cim_mfcc_int` of the clip | `model/stream_int.py` on the 1,000 clips | 0 differ |
| Open division: every vector the board reported against the expected one | `mlperf/check_session.py --open` | 1,000 / 1,000 (accuracy), 5 / 5 (performance); runner's 90.5 % = 905 / 1,000 recomputed |
| TFLM baseline (§9): every vector the board reported against TFLite Micro on the host | `mlperf/check_session.py` | 1,000 / 1,000 (accuracy), 5 / 5 (performance); runner's 90.1 % = 901 / 1,000 recomputed |
| TFLM baseline: the model array is the model file | `cmp` of the bytes in `kws_model_data.cpp` with `kws_ref_model.tflite` | identical (53,936 bytes) |
| HopCIM on the 256-KiB bitstream | `mlperf/probe.py smoke`, runner performance mode | 20 / 20, 5 / 5; 67,908 sequencer cycles; 197.900 inferences/s |
| The 256-KiB bitstream's tree against the final patch series | `sha256sum -c` of the generator output, `cmp` of every series file | equal except the two linker scripts and the linker sections of `configs/kws_nexys_256k.py` (the code/data split moved after the build started; firmware only) |
| Published results (§8) | `mlperf/public_kws.py`, each row read back from `public_kws_results.json` | 75 KWS rows; the table's rows recomputed |

## 7. Deviations from the reference DUT setup

- Performance: N = 2,500 instead of 70, to make each timed window last ≥ 10 s.
- `submitter_implemented.h` settings and C linkage (§3); the API's other two files are unchanged.
- The timer is the endpoint's cycle counter (the CPU's `mcycle` stops while it sleeps).
- 15.36 MHz is an FPGA clock. The latency in ms is specific to it; the cycle counts are the portable figures.
- Open division: the `td_samples` files are regenerated by matching (§5), not taken from MLPerf; 460,800 baud and
  the USB low-latency flag; N = 300.

## 8. Against MLPerf Tiny's published KWS results

MLCommons publishes every round's results with the runner's own logs (`github.com/mlcommons/tiny_results_v0.5` to
`v1.3`). `mlperf/public_kws.py` reads all 75 KWS submissions from those repositories (commits in
`mlperf/public_kws_results.json`): the runner's median throughput, its top-1, the median energy where measured, and
the processor, accelerator and clocks each submitter's system description states. The rows below are the latest
round of each kind of system, every FPGA entry, and the reference submission. All are closed division (the
reference model), except the one marked open.

**Cycles per inference** = latency × the clock of the unit that runs the network, as the submitter states it (a
range where it states one). This is a normalisation that lets a 15.36-MHz FPGA prototype stand next to silicon at
30–3,400 MHz. It is not a speed (see the caveats below).

| System (round) | Runs the network | Clock | Latency | Cycles per inference | Top-1 |
|---|---|---:|---:|---:|---:|
| **HopCIM (unverified)** | **CIM endpoint, layer sequencer; CPU asleep** | **15.36 MHz** | **5.053 ms** | **77.6 k** (network alone 67.9 k) | **90.1 %** |
| fpgaConvNet, ZedBoard (1.1) | FPGA dataflow accelerator, Zynq XC7Z020 | 100–143 MHz | 0.324 ms | 32–46 k | 91.1 % |
| Syntiant 9120 (1.0–1.3) | Syntiant Core 2 neural-network accelerator | 30.7 MHz | 4.367 ms | 134 k | 91.1 % |
| fpgaConvNet, Zybo (1.1) | FPGA dataflow accelerator, XC7Z010 | 125 MHz | 2.151 ms | 269 k | 91.0 % |
| fpgaConvNet, Cora Z7 (1.1) | FPGA dataflow accelerator, XC7Z007S | 143 MHz | 4.211 ms | 602 k | 91.0 % |
| K1 board (1.3) | RISC-V 64GCV core (vector) | 614.4 MHz | 1.394 ms | 857 k | 90.7 % |
| ST NUCLEO-U3C5 (1.3) | Cortex-M33 + DSP co-processor | 96 MHz | 16.531 ms | 1.59 M | 90.2 % |
| Renesas EK-RA8D1 (1.2) | Cortex-M85 (Helium SIMD) | 480 MHz | 3.465 ms | 1.66 M | 90.1 % |
| ST NUCLEO-H7A3 (1.2) | Cortex-M7 | 280 MHz | 11.318 ms | 3.17 M | 90.2 % |
| Andes D25F (0.7) | RISC-V D25F, TensorFlow Lite Micro | 60 MHz | 79.853 ms | 4.79 M | 90.1 % |
| ST NUCLEO-L4R5 (1.3) | Cortex-M4 | 120 MHz | 43.418 ms | 5.21 M | 90.2 % |
| Reference submission, NUCLEO-L4R5ZI (0.5) | Cortex-M4, TensorFlow Lite Micro 2.3.1 | 120 MHz | 181.917 ms | 21.8 M | 90.1 % |
| TFLite Micro on X-HEEP's CV32E20 (this work's CPU baseline, §9; unverified) | CV32E20, TFLM reference kernels | 15.36 MHz | 4,899.8 ms | 75.3 M | 90.1 % |
| Bosch NUCLEO-G0B1 (1.2) | Cortex-M0+ | 64 MHz | 474.608 ms | 30.4 M | 90.1 % |
| hls4ml/FINN, Arty A7-100T (0.7, **open**) | FPGA dataflow, a retrained 3-bit MLP | 100 MHz | 0.033 ms | 3.3 k | 82.5 % |

*HopCIM: Result not verified by MLCommons Association. Unverified results have not been through an MLPerf® review and
may use measurement methodologies and/or workload implementations that are inconsistent with the MLPerf
specification for verified results.*

What the table shows, and does not:
- **Accuracy:** HopCIM's 90.1 % is the reference model's own output on the 1,000 inputs (every vector equal to TFLite
  Micro's, §4). It is the same as the other submissions that report 90.1–90.2 %; Syntiant, fpgaConvNet and the K1
  board report 90.7–91.1 % in the closed division.
- **Cycles:** HopCIM needs fewer cycles per inference than Syntiant's neural-network core (134 k at 30.7 MHz, 146 k
  at 98.7 MHz) and fpgaConvNet on the two smaller Zynq parts (269 k, 602 k), and 11–390 times fewer than the CPU and
  DSP entries (the K1 board's vector core 11 times, the reference submission 281 times). fpgaConvNet on the XC7Z020
  needs fewer (32–46 k): a dataflow design generated for this one model, spread over a larger FPGA's fabric (its
  resource use is not in the submission).
- **Time at HopCIM's FPGA clock:** 5.05 ms is less than every Cortex-M0+, M4, M33 and M7 entry and the Andes RISC-V
  entries (11.3–474.6 ms), and more than Syntiant's 1.1-V variant at 98.7 MHz (1.481 ms), the Cortex-M85, the K1
  board and fpgaConvNet on the ZedBoard and Zybo.
- **The same FPGA family, open division:** hls4ml/FINN's KWS on an Arty A7-100T (the Nexys A7-100T's FPGA,
  xc7a100t) takes 0.033 ms with 42,518 LUT, 59.5 BRAM and 2 DSP (Borras et al., arXiv 2206.11791, Table 5), for a
  3-bit MLP retrained for the FPGA at 82.5 %, below the closed division's 90 %, one model per bitstream. HopCIM runs
  the unchanged int8 model on a programmable engine whose endpoint takes 8,116 LUT and 147 DSP (out of context,
  `BASELINE_S.md`).

Caveats that every use of this table must keep:
- **Cycles favour a slow clock.** HopCIM's memories answer in one cycle at 15.36 MHz; a microcontroller at
  100–480 MHz waits for its flash and SRAM. Cycles per inference are stated with the clock, never as "faster than".
- **No silicon clock.** What clock HopCIM's design would reach in silicon is not known; 15.36 MHz is an FPGA choice
  (`TIMING_SENSITIVITY.md`).
- **Energy is not comparable.** The published energies (Syntiant 31.5 µJ, the STM32 boards 245–1,431 µJ) are
  measured on chips with MLPerf's energy setup; HopCIM's 1.12 µJ is a 28-nm model estimate of the network alone
  [E]. They never share a column.
- **Rounds differ.** The rows come from rounds 0.5–1.3 (2021–2025); the runner and the rules were the same for KWS.

## 9. The CPU-only baseline under the same runner: TensorFlow Lite Micro on the CV32E20

Until now the CPU-only baseline was HopCIM's own plain-C network (`hopcim_cpu`, 47,974,801 cycles, `EVALUATION.md` §3).
Here it is a public software stack instead: TensorFlow Lite Micro, the runtime of MLPerf Tiny's reference submission,
running the same model file on the same board, clock and runner, so that both rows of the speed-up are measured by
MLCommons' harness.

**Setup.**

| Item | Value |
|---|---|
| Runtime | TensorFlow Lite Micro at commit `c0ecf6ff` (2026-11-12), the commit of the tflite-micro package that made `mlperf/reference_kws01.json`; the 34 sources the model links and their headers vendored unchanged by `mlperf/tflm_vendor.py` (`sw/applications/tflm_mlperf/tflm/`, `third_party/tflm/`, `third_party/tflm/VENDORED.md`) |
| Kernels | TFLM's reference kernels: TFLM has no optimised kernels for this core (its optimised sets are CMSIS-NN, Xtensa, CEVA, ARC) |
| Model, operators | `kws_ref_model.tflite` byte for byte (`kws_model_data.cpp`); the reference submission's six operators in its order |
| Build | TFLM's release build (NDEBUG, error strings stripped, static memory, no RTTI or exceptions) with its RISC-V target's defines and C++ flags, at X-HEEP's `-O2` (`mlperf/build_tflm.sh`) |
| System | X-HEEP with 256 KiB of RAM instead of 128 KiB (patch 0005, `configs/kws_nexys_256k.py`): code and the 53,936-byte model need 132 KiB, more than the 128-KiB build holds. Bitstream `xheep_nexys_bscan_cim128ks256k.bit` (sha256 `1ab7fef6…`): the baseline S with eight RAM banks, everything else the same (the CIM endpoint is in it, unused here); 15.36 MHz, setup slack +14.7 ns, 44,720 LUT, 114.5 BRAM tiles |
| Firmware | `sw/applications/tflm_mlperf`, ELF `tflm_mlperf_nexys_15m36.elf` (sha256 `554816cf…`); the same API files as `hopcim_mlperf` except the vendor name (`tflm-cpu`), `mlperf/devices_nexys_tflm.yaml` |
| Arena | 22,796 bytes used of 64 KiB (the reference reserves 200 KiB) |

**One deviation from the reference's `th_infer`.** The reference copies the input into the model's input tensor in
`th_load_tensor` and only calls `Invoke` in `th_infer`. TFLM's memory planner lets later layers reuse the input
tensor's arena bytes, so a second `Invoke` without a new copy computes on overwritten input: the first smoke run
showed it (20 of 20 exact on the first inference of each input, the output after 3 back-to-back inferences wrong,
`mlperf/runs/20261114_133221_tflm_smoke`). The runner's performance mode runs `infer N W` on one input, so this firmware
copies the 490 bytes inside `th_infer`, timed (4,969 cycles), as `hopcim_mlperf` times its FEAT write.

**Results** (`mlperf/runs/20261114_133743_tflm_smoke`, `20261114_134007_tflm_p`, `20261114_134212_tflm_a`):

| | Value |
|---|---|
| Runner's top-1 (accuracy mode, the runner's `tests_accuracy.yaml`) | **90.1 % (unverified)**, AUC 0.995: 901 / 1,000, the same as TFLite Micro on the host and as HopCIM (§4) |
| Board output = TFLite Micro output, int8, exact | **1,000 of 1,000** (accuracy), 5 of 5 (performance), 20 of 20 (smoke, also after back-to-back inferences) |
| Median throughput (runner; `tests_performance_tflm.yaml`: N = 3 after 1 warm-up, windows of 14.7 s) | **0.204 inferences/s (unverified)**, 4,899.8 ms per inference (windows 4,899.1–4,900.9 ms) |
| Cycles per inference at 15.36 MHz | **75.26 M**: `Invoke` 75,204,460–75,274,733 over the 1,000 inputs (data moves it by under 0.1 %), input copy 4,969 |
| Failed invokes | 0 (1,000 in the accuracy run, 20 in the performance run) |

**HopCIM on the same bitstream.** `hopcim_mlperf` built for the 256-KiB layout (`hopcim_mlperf_256k_nexys_15m36.elf`,
sha256 `c4518e9c…`) on `xheep_nexys_bscan_cim128ks256k.bit`: smoke 20 of 20 exact and exact after 2,000 inferences
(`mlperf/runs/20261114_150922_smoke`); the runner's performance mode 197.900 inferences/s (unverified), 5 of 5 outputs
exact, every window within a millisecond of §4's (`20261114_151007_p`); the sequencer 67,908 cycles every time, the
FEAT write 843. The extra RAM banks change nothing HopCIM measures, so both rows below come from one bitstream.

**Against HopCIM, on the same board, clock and runner:**

| Timed inference (runner's median) | Cycles at 15.36 MHz | Latency | HopCIM is |
|---|---:|---:|---:|
| TensorFlow Lite Micro on the CV32E20 (this section) | 75.26 M | 4,899.8 ms | |
| HopCIM's plain-C network on the CV32E20 (`hopcim_cpu`, network only, not under the runner; cycles from the board) | 47.97 M | 3,123 ms at 15.36 MHz | |
| **HopCIM, closed division (§4; the same on the 256-KiB bitstream)** | **77.6 k** | **5.053 ms** | **970 × fewer than TFLite Micro** |

Both are unverified (*Result not verified by MLCommons Association.*). Network alone: TFLite Micro's `Invoke`
75.24 M against the sequencer's 67,908 cycles, 1,108 times. Three things follow:
- **The earlier CPU baseline was not a weak one.** HopCIM's plain C is 1.57 times faster than TFLite Micro's reference
  kernels on this core, so the 706 times measured against it (47,974,801 / 67,909 cycles, `EVALUATION.md` §3, §11)
  understates the gain over the public stack.
- **A build moves TFLite Micro's cycles by about 1.4 %.** The first build of this firmware took 76.29–76.33 M cycles per
  `Invoke`, the second 75.22–75.26 M, with the same kernels and only the input copy moved (code layout and RAM bank
  conflicts), as the CPU-orchestrated network did before: the same clip took 12.87 M and 12.01 M cycles in two builds
  (`NETWORK.md`). The table uses the build of the runs.
- **Against other cores** (§8): the reference submission (TFLite Micro 2.3.1 on a Cortex-M4) needed 21.8 M cycles,
  the Andes D25F with TFLite Micro 4.79 M, a Cortex-M0+ with Bosch's engine 30.4 M. The CV32E20 is a small two-stage
  core without SIMD, and these submissions may use optimised kernels; the cycle counts are not a comparison of cores.

## 10. Reproduce

```bash
# once: the runner, the inputs, a venv (outside this repository)
git clone https://github.com/mlcommons/tiny.git ~/APlus_Project/mlperf_tiny/tiny            # 4addd0fa
git clone https://github.com/eembc/energyrunner.git ~/APlus_Project/mlperf_tiny/energyrunner  # cf7c2f26
python3 -m venv ~/venvs/mlperf_tiny && ~/venvs/mlperf_tiny/bin/pip install pyserial pyyaml numpy scikit-learn matplotlib pyusb tflite-micro
# the softmax parameters and the reference outputs
~/venvs/kwsgate/bin/python mlperf/softmax_params.py
~/venvs/mlperf_tiny/bin/python mlperf/reference.py
# firmware (X-HEEP tree from xheep/setup.sh, which links sw/applications/hopcim_mlperf)
xheep/build.sh <tree> app hopcim_mlperf_nexys_15m36 hopcim_mlperf "-DREFERENCE_CLOCK_Hz=15360000"
# on the board: smoke test, performance, accuracy (each checks itself with mlperf/check_session.py)
mlperf/board_mlperf.sh <tree>/../hopcim_mlperf_nexys_15m36.elf smoke
mlperf/board_mlperf.sh <tree>/../hopcim_mlperf_nexys_15m36.elf p
mlperf/board_mlperf.sh <tree>/../hopcim_mlperf_nexys_15m36.elf a
# open division: the raw clips (needs ~/venvs/kwsgate and kws_gate/data/test), the expected outputs, the firmware, the runs
~/venvs/kwsgate/bin/python mlperf/make_td_samples.py ~/APlus_Project/mlperf_tiny/datasets_open
~/venvs/mlperf_tiny/bin/python mlperf/reference_open.py
xheep/build.sh <tree> app hopcim_mlperf_open_nexys_15m36 hopcim_mlperf \
    "-DREFERENCE_CLOCK_Hz=15360000 -DHOPCIM_MLPERF_OPEN -DMAX_DB_INPUT_SIZE=32000 -DBAUD=460800u"
for m in smoke p a; do OPEN=1 mlperf/board_mlperf.sh <tree>/../hopcim_mlperf_open_nexys_15m36.elf $m; done
# the CPU-only baseline (§9): a 256 KiB X-HEEP tree, its bitstream, TensorFlow Lite Micro (vendored at the pinned
# commit by mlperf/tflm_vendor.py from a tflite-micro checkout), the firmware, the runs
XHEEP_VENV=~/APlus_Project/planenest/hw/x-heep/.venv xheep/setup.sh <tree256> configs/kws_nexys_256k.py
xheep/build.sh <tree256> s256
mlperf/build_tflm.sh <tree256>
for m in smoke p a; do TFLM=1 mlperf/board_mlperf.sh <tree256>/../tflm_mlperf_nexys_15m36.elf $m; done
# the published results (§8): sparse clones of mlcommons/tiny_results_v0.5 ... v1.3 (see the script's header)
python3 mlperf/public_kws.py ~/APlus_Project/mlperf_tiny/results
```

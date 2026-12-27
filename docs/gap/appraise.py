"""Paper x property matrix with stated and unstated limitations, for the 57 appraised records plus the missed papers (core + KWS-related in
sources.csv), and HopCIM coded the same way. Writes limitations_matrix.csv and prints the column summary.

Coded by Claude on 2026-12-15 (rows 10, 11, 21, 24 and M3 from the full texts on 2026-12-17), one coder, from the abstract (appraisal_texts.json) or, where marked "full", from the
project's earlier full-text reading (figures/lit_data.py, docs/NOVELTY_SYSTEM.md). To be verified by the student.
Codes: Y stated present; P partly; N stated absent, or excluded by the design (e.g. analog CIM cannot be bit-exact);
? not stated in the text used (NOT evidence of absence); - not applicable.
"""
import csv
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))

COLS = [
    ("model", "Published model unchanged"),
    ("exact", "Exact to an outside reference"),
    ("kws_hw", "KWS run on the hardware"),
    ("fe_chip", "Feature extraction on chip"),
    ("fe_std", "Standard MFCC kept"),
    ("fe_cim", "Front-end on the CIM"),
    ("digital", "Digital CIM"),
    ("sram", "SRAM CIM"),
    ("energy", "System/chip energy (not macro-only)"),
    ("silicon", "Measured silicon"),
    ("host", "Programmable host CPU"),
    ("cpu_free", "Network runs without the CPU"),
    ("live", "Live audio input"),
    ("stream", "Streaming decisions"),
    ("bench", "Standard benchmark, >= 10 classes"),
    ("far", "False alarms or noise reported"),
    ("oct", "On-chip training"),
    ("open", "Open artifacts"),
    ("validated", "Cost model validated on hardware"),
]

# idx: (short name, kind, evidence, codes in COLS order, {col: note}, stated limitations, unstated limitations)

# Codes per paper, grouped 5/5/5/4 in COLS order:
# [model exact kws_hw fe_chip fe_std] [fe_cim digital sram energy silicon] [host cpu_free live stream bench] [far oct open validated]
CODES = {
    0: "NNY?? ?NYNY ????? ????", 1: "NN?YN ?NNP? ????P ????", 2: "NNPNN NNNNY N-N?Y ?N??",
    3: "NN?YN ?NNY? ????P ????", 4: "NNN?? ?NNPN ???YY ????", 5: "N???? ????P ????? ????",
    6: "?NN?? ?NNPN ????Y ????", 7: "PNY?? ?N??Y ????P ????", 8: "P?YYY NP?YY YYP?Y ?N??",
    9: "?NN?? ?NNPN ????Y ????", 10: "NNY?? ?NPYY ????P ?N??", 11: "N?YYN NYYYY ????N ?Y??",
    12: "NNPNN NPYNN YNN?Y ?N??", 13: "NNPNN NNN?N YNN?? ?N??",
    14: "??--- -Y??? YN--- -???", 15: "?N--- -NY?Y Y?--- -?Y?", 16: "??--- -???Y YN--- -???",
    17: "??--- -YY?? YP--- -???", 18: "??--- -?YYY YN--- -???", 19: "??--- -???Y YN--- -???",
    20: "??--- -YYNY YN--- -???", 21: "P?Y?? ?YYYY YN??P ?Y??", 22: "-?--- -???N YP--- --??",
    23: "?N--- -N??? YN--- -???", 24: "?N--- -NYPN Y?--- -???", 25: "-N--- -NNNN YN--- --??",
    26: "??--- -Y??? Y?--- -???", 27: "N???? ???N? Y???? ????", 28: "??--- -P??? Y?--- -???",
    29: "-?--- -??PY Y?--- -???", 30: "?N--- -NN?Y Y?--- -???",
    31: "NNN?? ?NN?P N???? ????", 32: "NNN?? ?N?NN ????? ????", 33: "NN??? ?NNN? ????Y ????",
    34: "NNP?? ?NN?P ????? ?P??", 35: "?NN?? ?NNNN ????? ????", 36: "NNN?? ?N?NN ????N ?P??",
    37: "NNPYN NNNPY N???Y ????", 38: "N?YYN ---YN ??YYY ?NY?", 39: "??N?? ---?N ????? ????",
    40: "N?YYN ---YY NY?YY ????", 41: "??YYP ---YY NY??N ????", 42: "??Y?? ---?N ??Y?? ????",
    43: "??NYY ---PN NY??? ????", 44: "N?YYP ---YY NYY?N ????", 45: "N?YNN ---YY NY??Y ????",
    46: "N?YP? ---YY NY??Y Y???", 47: "N?YP? ---YY NY??Y Y???", 48: "N?Y?? ---YY ????Y ?Y??",
    49: "N?YNN ---YY ????N ????", 50: "N?YYY ---P? NY?Y? ????", 51: "????? ---?? ????? ????",
    52: "N?Y?? ---YY ??P?P ?Y??", 53: "??PYN ---PN ????? ????", 54: "N?Y?? ---?? YN??N ????",
    55: "PNY?N NPPYY YNN?Y ?N??", 56: "N???? ?P??? ????? ????",
}

P = {}  # filled below, one line per paper


def add(i, name, kind, ev, _unused, notes, stated, unstated):
    """Codes come from CODES[i]."""
    codes = CODES[i].replace(" ", "")
    assert len(codes) == len(COLS), (i, name, len(codes))
    P[i] = (name, kind, ev, codes, notes, stated, unstated)


# --- CIM for KWS ---------------------------------------------------------------------------------------------------
add(0, "Subthreshold SRAM SNN CIM (TCAS 2026)", "macro + prototype", "abstract", "",
    {"energy": "peak TOPS/W only", "bench": "KWS dataset not named"},
    "PVT sensitivity of subthreshold current-mode CIM (addressed by in-situ regulation)",
    "SNN model built for the macro; only peak TOPS/W, no energy per decision; analog current-mode, so not exact; dataset and classes not named")
add(1, "AM-CIM (TCAS 2025)", "architecture, 180 nm evaluation", "abstract", "",
    {"fe_std": "Mel energy only", "energy": "546 uW, evaluation (likely simulation)", "bench": "10 keywords, dataset not named"},
    "data-conversion cost of CIM (motivation)",
    "approximate analog memory trades accuracy (88.51 %, 10 keywords); 546 uW is high for always-on; silicon not stated")
add(2, "KWS-CIM eDRAM charge-domain macro (TCAS-I 2026)", "macro, silicon", "abstract + full", "",
    {"kws_hw": "accuracy is software inference with the macro's measured statistics (full)", "energy": "macro TOPS/W", "cpu_free": "macro only"},
    "energy vs accuracy trade-off of the two sensing modes; sensing offsets need calibration rows",
    "ternary DFSMN, binary weights (model built for the macro); no front-end; no system; KWS not end-to-end on chip")
add(3, "Multi-stationary eDRAM CIM, raw audio (JSTS 2026)", "processor", "abstract", "",
    {"fe_chip": "raw-audio stride convolution (FSSC) replaces MFCC", "energy": "system 0.62 uJ/decision stated", "bench": "10 keywords GSC"},
    "low depthwise utilisation and ADC energy in earlier CIM KWS (motivation)",
    "model redesigned for raw audio; analog ADC path; silicon measurement not stated; 10-keyword subset")
add(4, "FeFET streaming CIM (TETC 2024)", "architecture, simulation", "abstract", "",
    {"energy": "simulated 1.65 uJ/decision", "bench": "12 words"},
    "ADC offset hurts accuracy and yield (offset-aware training recovers 1.5-5.2 %, yield +5-39 %)",
    "simulation only; models retrained with noise injection, so not the published ones; FeFET maturity")
add(5, "KSPiM processing-near-memory Mamba (2025)", "SoC, 65 nm", "abstract", "",
    {"silicon": "manufactured; no measured figure in the abstract", "bench": "dataset not named"},
    "",
    "own Mamba model; no energy or power in the abstract; accuracy probably software; near-memory, not in-memory")
add(6, "Multibit ReRAM CIM processor (TCAS 2025)", "processor, 45 nm design", "abstract", "",
    {"energy": "0.74 uJ/decision, design-level", "bench": "GSC"},
    "computation non-linearity and ADC accuracy loss (reduced by 11.70 points)",
    "designed, not fabricated (45 nm with 'compatible ReRAM devices'); analog; network not named")
add(7, "Charge-pump analog CIM chip, retrainless (ASICON 2025)", "chip, 65 nm", "abstract", "",
    {"model": "'retrainless'; network not named", "energy": "5.26 nJ/decision, scope not stated", "bench": "10 words"},
    "ADC count and calibration-free ADC power (addressed)",
    "analog, so not exact; 10-word subset; front-end and system not described")
add(8, "Dong et al., heterogeneous TinyML SoC (JSSC 2025)", "SoC, 55 nm silicon", "abstract + full", "",
    {"model": "DS-CNN architecture retrained for 35 words (full)", "fe_std": "MFCC on a DSP (full)", "digital": "digital CIM only for wake-up/VAD (full)", "host": "Arm M0/M4 (full)"},
    "power management across blocks (the paper's subject)",
    "the CIM does not run the network; model retrained; exactness not discussed (full)")
add(9, "Multibit ReRAM CIM KWS processor (ISCAS 2025)", "conference version of 6", "abstract", "",
    {}, "as 6", "as 6 (same design)")
add(10, "Cap-ROM IMC / SRAM-NMC KWS SoC, 1.16 uW (VLSI 2026)", "SoC, 28 nm silicon", "full (2026-12-17)", "",
    {"model": "custom 1D-CNN built by transfer learning", "exact": "capacitive charge sharing with a 6-bit ADC; correlation with software R > 0.995",
     "sram": "SRAM near-memory; in-memory part is capacitive ROM", "energy": "1.16 uW, measured",
     "bench": "20 keywords stored, 5 active at once; 89.5-92.1 % on GSC v2", "oct": "transfer learning is done once, during training, not on chip"},
    "model size grows with vocabulary (motivation)",
    "mask-ROM weights fix most of the network at fabrication; analog, so not exact; feature extraction not described")
add(11, "On-chip-training KWS chip, all-digital CIM (TVLSI 2025)", "chip, 28 nm silicon", "full (2026-12-17)", "",
    {"model": "own five-layer binarised DS-CNN", "kws_hw": "inference is on a separate engine; the CIM cluster only does training",
     "fe_std": "non-overlapping-framed serial MFCC", "fe_cim": "CIM used for training only", "digital": "all-digital isolated-bitline CIM",
     "energy": "9.9 nJ/decision at 0.37 V, measured", "bench": "97.3 % on 2 GSC keywords; private 3-class set"},
    "",
    "the digital CIM never runs the keyword network for inference; 2-3 classes, not comparable; no accuracy against an unquantised or published model")
add(12, "CIMR-V (2025 record; ISCAS 2024)", "accelerator, 28 nm synthesis", "abstract + full", "",
    {"digital": "1-bit SRAM CIM (full)", "energy": "3707 TOPS/W at 1 bit, synthesis", "cpu_free": "CIM-type RISC-V instructions", "bench": "12 classes (full)"},
    "",
    "binary model; synthesis only; 1-bit TOPS/W not comparable; no front-end; CPU issues CIM instructions")
add(13, "RV-Flash: RISC-V + eFlash CIM (ASP-DAC 2025)", "accelerator, place and route", "abstract + full", "",
    {"model": "HRepFSMN, hybrid binary/FP", "cpu_free": "RISC-V orchestrates both fabrics"},
    "binarising depthwise layers saves little (motivation)",
    "model redesigned; no measured silicon or energy; no front-end; CPU in the loop")
# --- RISC-V SoCs with CIM (not KWS) ------------------------------------------------------------------------------
add(14, "In-pipeline digital IMC in RISC-V vector (arXiv 2026)", "architecture", "abstract", "",
    {"energy": "throughput only (137 GOP/s)", "cpu_free": "CIM inside the CPU pipeline"}, "", "no energy figure; implementation level not stated")
add(15, "Acore-CIM, mixed-signal, RISC-V calibration (TCAD 2026)", "SoC, 22 nm silicon", "abstract", "",
    {"open": "open-source programming and test strategy"}, "analog variation causes errors (addressed by self-calibration)", "mixed-signal, so not exact")
add(16, "Vecim, CIM vector register file (ISSCC 2024)", "chip", "abstract", "",
    {}, "data movement and VRF complexity (motivation)", "abstract gives no CIM type; vector co-processor driven by the CPU")
add(17, "Programmable DCIM RISC-V SoC, Ibex (Purdue thesis 2025)", "thesis, RTL", "abstract", "",
    {"cpu_free": "engine ISA; Ibex is the control plane"}, "", "implementation and measurement level not stated")
add(18, "SAFER: sparse CIM + RISC-V (ESSCIRC 2025)", "chip, 28 nm", "abstract", "",
    {"energy": "macro and chip TOPS/W both given", "cpu_free": "RISC-V moves data"}, "", "")
add(19, "PipeCIM (TCAS 2024)", "chip, 55 nm", "abstract", "",
    {"cpu_free": "RISC-V instructions control the dataflow"}, "low MAC utilisation, off-chip access (motivation)", "")
add(20, "RDCIM, full-digital CIM + RISC-V (TCAS 2024)", "chip, 55 nm", "abstract", "",
    {"energy": "macro TOPS/W", "cpu_free": "5 RISC-V instructions adjust the DCIM"}, "area overhead of DCIM periphery (addressed)", "energy given for the macro; no end-to-end network in the abstract")
add(21, "EPIC: digital IMC RISC-V MCU (ESSCIRC 2025)", "MCU, 28 nm silicon", "full (2026-12-17)", "",
    {"model": "TFLite files of all four original MLPerf Tiny models, with parameter sizes equal to the reference models (53/325/96/270 KB); 'unchanged' is not stated",
     "exact": "supports the TFLite Micro quantisation scheme; no accuracy and no equality test reported",
     "kws_hw": "DS-CNN 0.41 ms, 18.56 uJ, measured", "energy": "per inference, whole chip, measured",
     "cpu_free": "the CPU does the pooling division, and fully connected and softmax layers are not accelerated",
     "bench": "Speech Commands DS-CNN, but no accuracy given", "validated": "profiles and simulated speed-ups only; no model-against-chip comparison"},
    "IMC macros are bulky, so only one layer is buffered at a time (stated)",
    "no accuracy reported for any network; no front-end described; 18.56 uJ per DS-CNN inference, so built for speed rather than always-on")
add(22, "CPU-CIM coordination in a small RISC-V SoC (2026)", "RTL simulation", "abstract", "",
    {"cpu_free": "CPU submits tasks; a data-movement engine executes"}, "host-accelerator data coordination is the bottleneck (motivation)", "RTL simulation; no energy")
add(23, "EAGLE: analog CIM + RISC-V clusters (TCAS 2026)", "architecture", "abstract", "",
    {"cpu_free": "RISC-V clusters run the non-MAC operations"}, "analog CIM cannot run end-to-end alone (motivation)", "implementation level not stated")
add(24, "Always-on AI-IoT SoC, nvSRAM CIM (TCAS 2024)", "SoC, layout", "full (2026-12-17)", "",
    {"exact": "analog CIM with 5-bit ADCs; > 90 % on ResNet-20", "digital": "analog charge accumulation", "sram": "nvSRAM",
     "energy": "2.31-4.03 uJ/inference and 7.94 uW waiting, from post-layout simulation", "silicon": "implemented to layout; power from simulation"},
    "SRAM leakage, external memory access (motivation)",
    "not KWS; prior art for power gating and event-driven inference skipping (HopCIM-AP); no study of decision rate")
add(25, "Memristive CIM with RISC-V (2024)", "simulation", "abstract", "",
    {}, "", "simulation with a device model; only logic (AND) operations")
add(26, "RV-CIM, DCIM cluster mapping (LNCS 2026)", "title only", "title", "",
    {}, "", "no abstract available")
add(27, "GRU-RVCIM (ESL 2026)", "architecture", "abstract", "",
    {"energy": "9 TOPS/W for a 4b MVM", "bench": "GSC, classes not named"}, "", "macro-level efficiency only; implementation level not stated")
add(28, "Flexible CIM accelerators (ETH thesis 2026)", "thesis", "abstract", "",
    {}, "", "abstract too general to code")
add(29, "MCU with math unit + CIM (VLSI 2026)", "chip, 28 nm", "abstract", "",
    {"energy": "< 2 W, 1 GHz"}, "", "high-performance part, not always-on")
add(30, "MEGATRON, analog PCM CiM + RISC-V (arXiv 2026)", "SoC, 28 nm", "abstract", "",
    {}, "4-bit effective weight precision", "analog PCM, so not exact")
# --- CIM works with KWS only as a benchmark -------------------------------------------------------------------------
add(31, "Nonlinear activation in analog crossbars (Nat. Commun. 2025)", "array experiment + simulation", "abstract", "",
    {"kws_hw": "KWS simulated"}, "", "KWS result simulated; array measured for the activation only")
add(32, "HamQ quantisation for analog CIM (Sensors J. 2024)", "method, simulation", "abstract", "",
    {}, "existing methods ignore training energy (motivation)", "simulation; retrained model")
add(33, "ReRAM CIM macro, SNN/ANN modes (APCCAS 2025)", "macro", "abstract", "",
    {"energy": "1b-TOPS/W, macro"}, "cell variation, RC delay (mitigated)", "macro only; models built for the macro")
add(34, "Hybrid RRAM-MRAM crossbars (JAP 2025)", "device arrays", "abstract", "",
    {"bench": "> 85 %, 790-bit binarised model"}, "device stochasticity and defects", "tiny binarised model; accuracy far below standard")
add(35, "VG-SOT analog IMC, transformer (DSD 2026)", "estimate", "abstract", "",
    {}, "limited precision and non-idealities of analog IMC", "estimates only")
add(36, "Few-shot learning on memristor Mosaic (NICE 2024)", "simulation", "abstract", "",
    {"bench": "Spiking Heidelberg Digits"}, "", "simulation; not a KWS benchmark")
add(37, "Analogue speech recognition (Nature 2025)", "physical devices", "abstract", "",
    {"fe_chip": "in-materia analogue feature extraction", "energy": "per stage"}, "", "analog throughout; model trained for the devices")
add(56, "SENECA neuromorphic DSE (Front. Neurosci. 2024)", "design-space study", "abstract", "", {}, "", "neuromorphic; KWS one of four benchmarks")
# --- KWS chips and systems without CIM ---------------------------------------------------------------------------
add(38, "NAS + GNN KWS on FPGA (LNCS 2026)", "FPGA", "abstract", "",
    {"fe_chip": "neuromorphic auditory sensor, events", "energy": "1.12 W FPGA", "live": "real-time event stream from the sensor", "open": "GitHub"},
    "", "no MFCC; 1.12 W; FPGA, no ASIC")
add(39, "FPGA KWS accelerator, data reuse (2026)", "simulation", "abstract", "",
    {}, "", "Vivado simulation only; little detail")
add(40, "DeltaKWS (TCAS 2024)", "chip, 65 nm", "abstract", "",
    {"fe_chip": "IIR band-pass feature extractor"}, "", "own delta-RNN; feature extractor replaces MFCC")
add(41, "KWS chip, multiplier-free MFCC (IEICE 2025)", "chip, 65 nm", "abstract", "",
    {"fe_std": "approximated MFCC", "bench": "1 keyword"}, "", "1-keyword task")
add(42, "KWS audio SoC prototype demo (2025)", "FPGA demo", "abstract", "",
    {"live": "live FPGA demo"}, "", "demo paper, no numbers")
add(43, "40 nm KWS accelerator (Lund thesis 2026)", "post-synthesis", "abstract", "",
    {"energy": "post-synthesis, duty-cycled"}, "", "not fabricated")
add(44, "0.61 uW KWS ASIC, serial-FFT MFCC (JSSC 2024)", "chip, 28 nm", "abstract", "",
    {"fe_std": "MFCC with GA-optimised bit widths", "live": "on-chip front-end for a passive microphone", "bench": "2 keywords"},
    "", "binarised model; 2-keyword task")
add(45, "2.91 nJ KWS chip, 5T-SRAM (JSSC 2024)", "chip, 28 nm", "abstract", "",
    {"fe_chip": "fast-sampling CNN replaces the feature extractor", "bench": "11 classes"}, "", "own model, no feature extractor")
add(46, "1.73 nJ KWS + speaker verification (ISSCC 2024)", "chip, 28 nm", "abstract", "",
    {"far": "FAR 1.8 %", "bench": "12 classes"}, "high FAR of earlier chips (motivation)", "own model")
add(47, "1.73 nJ KWS + speaker verification (JSSC 2025)", "journal version of 46", "abstract", "",
    {}, "as 46", "as 46")
add(48, "13.5 uW 35-keyword KWS, on-chip training (ISSCC 2025)", "chip, 28 nm", "abstract", "",
    {}, "accented users missed by generic models (motivation)", "")
add(49, "KWS chip with LIF neurons (2025)", "chip, 65 nm", "abstract", "",
    {"bench": "4 classes"}, "", "4-class task")
add(50, "9.7 uW KWS, streaming MFCC + INT8 DS-CNN (2026)", "processor, 28 nm", "abstract", "",
    {"model": "own 22.6k-parameter DS-CNN", "energy": "9.7 uW, measurement not stated", "bench": "dataset not named"},
    "", "closest dedicated pipeline to HopCIM's (MFCC + INT8 DS-CNN), but not CIM, own model, no host")
add(51, "EchoChat audio SoC (Integration 2026)", "title only", "title", "", {}, "", "no abstract available")
add(52, "7.5 uW 35-keyword KWS, on-chip training (JSSC 2026)", "chip, 28 nm", "abstract", "",
    {"live": "accented recordings, 20 speakers (not live)", "bench": "own accented dataset"}, "generic models fail accented speakers (motivation)", "")
add(53, "ASAP-FE feature extractor (ISLPED 2025)", "FPGA + 45 nm synthesis", "abstract", "",
    {}, "", "front-end only")
add(54, "KWT-Tiny on RISC-V (SOCC 2024)", "RISC-V platform", "abstract", "",
    {"model": "retrained 35 -> 2 classes, -10 % accuracy (stated)", "cpu_free": "custom instructions on the CPU"},
    "10 % accuracy loss from shrinking to 2 classes", "2-class task")
add(55, "HTVM on DIANA (2024)", "compiler, 22 nm chip", "abstract + full", "",
    {"model": "DS-CNN first filter changed to 7x5 (full)", "exact": "analog core loses 2-5 points on ResNets (full)", "digital": "digital core + analog SRAM CIM"},
    "", "model changed to fit; CPU orchestrates; analog core not exact")
# Papers in the window and in scope that the 2026-12-14 search did not return (found by checking the search against
# papers already read in full for docs/NOVELTY_SYSTEM.md and docs/LITERATURE_REVIEW.md). Coded from those full-text notes.
MISSED = [
    dict(idx="M1", paper="iMCU, digital IMC RISC-V MCU (JSSC 2024)",
         title="iMCU: A 28-nm Digital In-Memory Computing-Based Microcontroller Unit for TinyML", year="2024",
         doi="", arxiv="", group="missed by search", kind="MCU, 28 nm silicon",
         evidence="full (accepted manuscript; NOVELTY_SYSTEM.md)",
         codes="P?PNN NY?YY YPN?P ????",
         notes={"model": "published models through TFLM (MLPerf Tiny ResNetv1; tiny-conv for 4 keywords); unchanged int8 weights not stated",
                "kws_hw": "4 keywords, tiny-conv", "fe_chip": "no MFCC", "sram": "32 KB digital IMC; cell type not checked",
                "energy": "102.18 uJ per ResNetv1 inference, measured", "cpu_free": "TFLM on the RISC-V core drives the IMC",
                "bench": "MLPerf Tiny ResNetv1; KWS task is a 4-keyword subset"},
         stated="", unstated="no DS-CNN, no MFCC, no bit-exactness statement; KWS is 4 keywords; depthwise not mentioned"),
    dict(idx="M2", paper="Fu et al., FFT-BFNet KWS chip (TVLSI 2026)",
         title="A 95.3% 12-class, 108-nJ/inference keyword spotting chip with hybrid FFT-BFNet architecture and exponent-aware nonuniform quantization in 65-nm CMOS",
         year="2026", doi="10.1109/TVLSI.2025.3632791", arxiv="", group="missed by search", kind="KWS chip, 65 nm silicon",
         evidence="full (NOVELTY_SYSTEM.md)",
         codes="NPYYP ---YY NYN?Y ????",
         notes={"model": "BFNet distilled from a DS-CNN teacher, 6-bit nonuniform weights", "exact": "chip equals its own quantised model (stated); not an outside reference",
                "fe_std": "log-mel, no DCT", "energy": "108 nJ per inference, measured", "host": "no host; an FPGA feeds the clips",
                "live": "clips from an FPGA", "bench": "12 classes, 95.3 %"},
         stated="", unstated="custom network; front-end without DCT; no live input; FFT core shared with the network (about 45 % area shared)"),
    dict(idx="M3", paper="Li et al., TinyML SoC with adjustable-density CIM (TCAS-I 2026)",
         title="A 28-nm Versatile TinyML SoC With Flexible Hetero-Fabric Dataflow Orchestration and Compute/Storage-Density-Adjustable CIM",
         year="2026", doi="10.1109/tcsi.2026.3720642", arxiv="", group="missed by search", kind="SoC, 28 nm silicon",
         evidence="full (2026-12-17)",
         codes="NPY?? ?YYYY Y???Y ????",
         notes={"model": "keyword DS-CNN replaced by an LSTM (stated); ResNet8 and MobileNetV1 use 6/7/8-bit weights",
                "exact": "chip results are compared with the authors' software reference; accuracy loss 0.39 % and 0.15 % against their 8-bit models",
                "sram": "10T cells, digital look-up-table CIM", "energy": "0.25-0.50 mW at 30-60 inferences/s, measured",
                "bench": "90.2 % on 12 classes; meets all four MLPerf Tiny accuracy targets"},
         stated="voltage scaling during a run not yet on chip; look-up-table mode per layer not optimal",
         unstated="not the published networks; no front-end described; no cycle model; idle power not reported"),
]

HOPCIM = ("HopCIM (this work)", "RTL + FPGA board", "project", "YYYYY YYPPN YYYYY PNNY",
          {"sram": "digital CIM emulated on an FPGA", "energy": "system model estimate [E]", "far": "room reports per hour", "open": "repository private"},
          "no silicon; energy modelled; level gate loses soft far speech", "")


def main():
    texts = json.load(open(os.path.join(HERE, "appraisal_texts.json")))
    keys = [c for c, _ in COLS]
    rows = []
    for i, t in enumerate(texts):
        name, kind, ev, codes, notes, stated, unstated = P[i]
        codes = codes.replace(" ", "")
        r = dict(idx=i, paper=name, title=t["title"], year=t["year"], doi=t["doi"], arxiv=t["arxiv_id"], group=t["group"],
                 kind=kind, evidence=ev)
        for k, c in zip(keys, codes):
            r[k] = c + (f": {notes[k]}" if k in notes else "")
        r.update(stated_limitations=stated or "none stated in the text used", unstated_limitations=unstated)
        rows.append(r)
    for m in MISSED:
        codes = m["codes"].replace(" ", "")
        assert len(codes) == len(keys), m["idx"]
        r = {k: m[k] for k in ("idx", "paper", "title", "year", "doi", "arxiv", "group", "kind", "evidence")}
        for k, c in zip(keys, codes):
            r[k] = c + (f": {m['notes'][k]}" if k in m["notes"] else "")
        r.update(stated_limitations=m["stated"] or "none stated in the text used", unstated_limitations=m["unstated"])
        rows.append(r)
    h = HOPCIM
    r = dict(idx="H", paper=h[0], title="", year="", doi="", arxiv="", group="", kind=h[1], evidence=h[2])
    for k, c in zip(keys, h[3].replace(" ", "")):
        r[k] = c + (f": {h[4][k]}" if k in h[4] else "")
    r.update(stated_limitations=h[5], unstated_limitations=h[6])
    rows.append(r)
    with open(os.path.join(HERE, "limitations_matrix.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    # column summary over the papers (HopCIM excluded)
    print(f"{'property':40s}  Y  P  N  ?  -   ({len(rows) - 1} papers)")
    for k, label in COLS:
        v = [row[k][0] for row in rows[:-1]]
        print(f"{label:40s} " + " ".join(f"{v.count(c):2d}" for c in "YPN?-"))


if __name__ == "__main__":
    main()


def write_tables():
    """limitations_tables.md: the matrix (codes only) and the per-paper limitations, from limitations_matrix.csv."""
    rows = list(csv.DictReader(open(os.path.join(HERE, "limitations_matrix.csv"), encoding="utf-8")))
    ab = ["Mod", "Ex", "KWS", "FEc", "MFCC", "FEcim", "Dig", "SRAM", "En", "Si", "Host", "NoCPU", "Live", "Strm",
          "Bench", "FAR", "OCT", "Open", "Val"]
    keys = [k for k, _ in COLS]
    out = ["# Paper x property matrix (generated by appraise.py from limitations_matrix.csv)", "",
           "Codes: **Y** stated present, **P** partly, **N** stated absent or excluded by the design, **?** not stated "
           "in the text used (not evidence of absence), **-** not applicable. Notes behind each code are in the CSV.", "",
           "| Abbrev. | Property |", "|---|---|"]
    out += [f"| {a} | {l} |" for a, (_, l) in zip(ab, COLS)]
    out += ["", "| # | Paper | Evidence | " + " | ".join(ab) + " |", "|---|---|---|" + "---|" * len(ab)]
    for r in rows:
        cells = [r[k][0] for k in keys]
        name = r["paper"] if r["idx"] != "H" else f"**{r['paper']}**"
        out.append(f"| {r['idx']} | {name} | {r['evidence']} | " + " | ".join(cells) + " |")
    papers = rows[:-1]
    out += ["", f"**Count over the {len(papers)} papers (HopCIM excluded):**", "", "| | " + " | ".join(ab) + " |",
            "|---|" + "---|" * len(ab)]
    for code in "YPN?-":
        out.append(f"| {code} | " + " | ".join(str(sum(r[k][0] == code for r in papers)) for k in keys) + " |")
    out += ["", "## Stated and unstated limitations, per paper", "",
            "*Stated*: what the authors present as a limitation or as the problem they address. *Unstated*: limits that "
            "follow from the text but that the abstract does not present as limits (the coder's inference; check "
            "against the full text).", "", "| # | Paper | Stated | Unstated |", "|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r['idx']} | {r['paper']} | {r['stated_limitations']} | {r['unstated_limitations'] or '-'} |")
    open(os.path.join(HERE, "limitations_tables.md"), "w", encoding="utf-8").write("\n".join(out) + "\n")


if __name__ == "__main__":
    write_tables()

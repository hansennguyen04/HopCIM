"""Manual screen of sources.csv (run after search.py). Adds: relevance, group, memory, compute_domain, note.

Judged by Claude from title and abstract on 2026-12-15, and from the project's own notes where marked (proj). The
student must verify each row before citing it: memory and compute domain are "?" when neither text says.
relevance: core = in scope (CIM for KWS, or a RISC-V SoC/MCU with a CIM macro); related = useful for the gap analysis
(KWS chips without CIM, near-memory RISC-V, tools); off = matched the words only. Unlisted rows keep relevance "".
"""
import csv
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))

# title prefix (case-insensitive, punctuation ignored) -> relevance, group, memory, compute_domain, note
M = {
    # ---- CIM for keyword spotting
    "a pvt resilient subthreshold sram based in memory computing": ("core", "CIM-KWS", "SRAM", "analog (current-mode)", "SNN macro; KWS as a benchmark (verify)"),
    "am cim approximate memory based near sensor": ("core", "CIM-KWS", "?", "?", "near-sensor CIM for KWS"),
    "kws cim a charge domain edram": ("core", "CIM-KWS", "eDRAM", "analog (charge)", "in the literature review (C2)"),
    "a multi stationary computing in memory processor": ("core", "CIM-KWS", "eDRAM (proj)", "analog (ADC)", "KWS from raw audio; JSTS'26 in project notes"),
    "a fefet based adc offset robust": ("core", "CIM-KWS", "FeFET", "analog (ADC)", "streaming KWS"),
    "kspim a 65nm processing near memory": ("core", "CIM-KWS", "?", "near-memory", "state-space model; no abstract retrieved"),
    "a multibit reram computing in memory processor": ("core", "CIM-KWS", "ReRAM", "analog (ADC)", ""),
    "a 65nm analog computing chip with reconfigurable charge pump": ("core", "CIM-KWS", "?", "analog", "5.26 nJ/decision, retrainless"),
    "an on chip training keyword spotting chip": ("core", "CIM-KWS", "?", "?", "no abstract retrieved"),
    "a 0 74": ("core", "CIM-KWS", "ReRAM", "analog (multi-level)", "0.74 uJ/decision"),
    "a 0 0257 mm": ("core", "CIM-KWS", "Cap-ROM + 5T-SRAM", "analog IMC + near-memory", "1.16 uW KWS SoC"),
    "a heterogeneous tinyml soc with systematic minimum energy": ("core", "CIM-KWS", "?", "digital (proj)", "Dong et al.; CIM only for the wake-up/VAD stage (proj); closest system in NOVELTY_SYSTEM"),
    "cimr v an end to end sram based cim accelerator with risc v": ("core", "CIM-KWS + RISC-V-CIM", "SRAM (10T, 1-bit, proj)", "? (binary)", "28 nm synthesis, Ibex host (proj); not the student's group"),
    "risc v driven orchestration of vector processing units and eflash": ("core", "CIM-KWS + RISC-V-CIM", "eFlash", "analog?", "binarised FSMN; RV-Flash ASP-DAC'25 (proj)"),
    # CIM with KWS only as one benchmark, devices, methods
    "efficient nonlinear function approximation in analog resistive": ("related", "CIM (KWS benchmark)", "ReRAM", "analog", "RNN activation in the ADC"),
    "hamq hamming weight based": ("related", "CIM (KWS benchmark)", "?", "analog", "quantisation method"),
    "energy efficient reram based in memory computing with dual": ("related", "CIM (KWS benchmark)", "ReRAM", "analog (PWM)", ""),
    "device physics co design of hybrid rram mram": ("related", "CIM (KWS benchmark)", "RRAM + MRAM", "analog", "device level"),
    "multi level vg sot in memory computing": ("related", "CIM (KWS benchmark)", "SOT-MRAM", "analog", "KWS transformer"),
    "hardware aware few shot learning on a memristor": ("related", "CIM (KWS benchmark)", "memristor", "analog", "SNN, meta-learning"),
    "analogue speech recognition based on physical computing": ("related", "CIM (KWS benchmark)", "memristor", "analog", ""),
    "optimizing event based neural networks on digital neuromorphic": ("related", "neuromorphic", "?", "digital near/in-memory", "KWS as a benchmark"),
    "a 0 61 w fully integrated keyword spotting asic": ("related", "KWS chip", "?", "digital near-memory", "in the literature review; 0.61 uW"),
    "end to end keyword spotting on fpga using graph neural": ("related", "KWS FPGA", "FPGA BRAM", "compute-near-memory", "raw audio, neuromorphic auditory sensor"),
    "nextumax": ("off", "", "", "", "ReRAM simulation framework, not KWS"),
    "o do real time open vocabulary": ("off", "", "", "", "no accelerator"),
    "comparative analysis of neuromorphic hardware": ("off", "", "", "", "review of neuromorphic families"),
    # ---- RISC-V SoCs / MCUs with a CIM macro
    "in pipeline integration of digital in memory computing into risc v vector": ("core", "RISC-V-CIM", "?", "digital", ""),
    "acore cim": ("core", "RISC-V-CIM", "SRAM", "mixed-signal", "RISC-V-controlled self-calibration"),
    "30 6 vecim": ("core", "RISC-V-CIM", "SRAM? (vector register file)", "?", "ISSCC 2024"),
    "a programmable compute in memory enabled risc v soc": ("core", "RISC-V-CIM", "SRAM", "digital", ""),
    "safer sparsity integrated compute in memory": ("core", "RISC-V-CIM", "SRAM", "?", ""),
    "pipecim": ("core", "RISC-V-CIM", "?", "?", "RISC-V extended instructions"),
    "rdcim": ("core", "RISC-V-CIM", "SRAM", "digital", "full-digital CIM processor"),
    "epic a sub 6mw in memory computing based risc v": ("core", "RISC-V-CIM", "?", "digital?", "MCU with on-chip training"),
    "a lightweight hybrid architecture with local buffer reuse": ("core", "RISC-V-CIM", "?", "?", "CPU-CIM data coordination in a small RISC-V SoC"),
    "eagle a flexible heterogeneous analog compute in memory": ("core", "RISC-V-CIM", "?", "analog", "RISC-V programmable multi-core"),
    "an 2 31uj inference ultra low power always on event driven": ("core", "RISC-V-CIM", "nvSRAM", "?", "always-on AIoT SoC"),
    "memristive based in memory computing using novel risc v": ("core", "RISC-V-CIM", "memristor", "?", "no abstract retrieved"),
    "rv cim energy delay optimized mapping": ("core", "RISC-V-CIM", "?", "digital?", "multi-core, mapping co-design"),
    "gru rvcim": ("core", "RISC-V-CIM", "?", "?", ""),
    "hardware architecture and system level software optimization for flexible compute in memory": ("core", "RISC-V-CIM", "?", "analog?", "verify the RISC-V host"),
    "a high performance microcontroller with mathematical function unit": ("core", "RISC-V-CIM", "?", "?", "RISC-V MCU with a CIM accelerator"),
    "megatron a 28nm analog pcm": ("core", "RISC-V-CIM", "PCM", "analog + digital", "verify the RISC-V host"),
    "htvm efficient neural network deployment": ("related", "compiler (DIANA)", "SRAM (DIANA)", "analog + digital", "in the literature review; runs the DS-CNN with a changed first filter"),
    "x heep an open source configurable": ("related", "platform", "", "", "HopCIM's host MCU"),
    "a full system co simulation platform for evaluating edge machine learning": ("related", "tool", "", "", "RISC-V QEMU + CIM co-simulation"),
    "thermally constrained codesign of heterogeneous 3 d": ("related", "tool", "", "", "CIM + RISC-V thermal framework"),
    "hardware to software interface tutorial for processing in memory": ("related", "tool", "", "", "RISC-V firmware drives a digital memory macro"),
    "medea a design time multi objective manager": ("related", "RISC-V-NMC", "", "near-memory", "HEEPtimize (X-HEEP family)"),
    "supporting a virtual vector instruction set on a commercial compute in sram": ("related", "compute-in-SRAM", "SRAM", "digital (associative)", "GSI APU"),
    # near-memory with RISC-V
    "scalable and risc v programmable near memory computing": ("related", "RISC-V-NMC", "SRAM", "near-memory", ""),
    "efficient processing in memory system based on risc v": ("related", "RISC-V-PIM", "?", "?", ""),
    "arcane adaptive risc v cache": ("related", "RISC-V-NMC", "SRAM (cache)", "near-memory", ""),
    "a high throughput low power sram based spiking neuron": ("related", "RISC-V-NMC", "SRAM", "near-memory", "SNN, SKY130"),
    "keep all in memory with maxwell": ("related", "RISC-V-NMC", "SRAM", "near-memory", ""),
    "near memory computing architectures for scalable edge ai": ("related", "RISC-V-NMC", "SRAM", "near-memory", ""),
    "nmcu cnn": ("related", "RISC-V-NMC", "?", "near-memory", "22 nm FDSOI"),
    "tightly coupled near memory matrix unit for risc v": ("related", "RISC-V-NMC", "?", "near-memory", ""),
    "quinn quantized inference and dataflow": ("related", "RISC-V-NMC", "?", "near-memory", ""),
    "ame pim": ("related", "RISC-V-PIM", "HBM", "PIM", "HBM-PIM, not edge"),
    # off
    "genef": ("off", "", "", "", "DNA alignment, 3D-stacked DRAM PIM"),
    "technological sovereignty": ("off", "", "", "", ""),
    "efficient transformer adaptation for analog in memory": ("off", "", "", "", "transformer adaptation"),
    "a survey on deep learning hardware accelerators for heterogeneous hpc": ("off", "", "", "", "HPC survey"),
    "ibm quantum enhanced hybrid": ("off", "", "", "", ""),
    "exploring finn neural network accelerators": ("off", "", "", "", "SRAM-based FPGA, no CIM"),
    "self healing architecture for risc v soft core": ("off", "", "", "", "SRAM-based FPGA, no CIM"),
    # ---- excluded by the automatic screen but related: KWS chips without CIM, RISC-V audio
    "deltakws": ("related", "KWS chip", "", "digital", "36 nJ/decision, 65 nm"),
    "a 0 05 mm2 2 91 nj decision keyword spotting": ("related", "KWS chip", "5T-SRAM", "digital", "JSSC 2024"),
    "17 9 a 1 8 far": ("related", "KWS chip", "", "?", "ISSCC 2024, 1.73 nJ/decision"),
    "a 1 8 far 2 ms decision latency 1 73 nj": ("related", "KWS chip", "", "?", "JSSC 2025 version of ISSCC 17.9"),
    "37 8 a 13 5 w 35 keyword": ("related", "KWS chip", "", "?", "ISSCC 2025, on-chip training"),
    "a 7 5 i i w 35 keyword end to end keyword spotting": ("related", "KWS chip", "", "?", "JSSC"),
    "a 9 7 w end to end keyword spotting processor with streaming mfcc": ("related", "KWS chip", "", "digital", "streaming MFCC, 28 nm"),
    "a low power keyword spotting chip with multiplier free mfcc": ("related", "KWS chip", "", "digital", ""),
    "a keyword spotting kws chip featuring a bio inspired neuron": ("related", "KWS chip", "", "?", "65 nm"),
    "asap fe energy efficient feature extraction": ("related", "KWS front-end", "", "", "ISLPED 2025"),
    "echochat": ("related", "KWS chip", "", "?", "audio SoC"),
    "prototype a keyword spotting based intelligent audio soc": ("related", "KWS chip", "", "?", ""),
    "40nm cmos ultra low power keyword spotting": ("related", "KWS chip", "", "?", "thesis"),
    "fpga based keyword spotting accelerator with data reuse": ("related", "KWS FPGA", "", "", ""),
    "kwt tiny risc v accelerated": ("related", "RISC-V KWS", "", "", "KWS transformer on RISC-V"),
    "cosmic a multi vector core heterogeneous risc v soc for intelligent audio": ("related", "RISC-V audio SoC", "", "", "Intel 16"),
    "siracusa a 16 nm heterogenous risc v soc": ("related", "RISC-V-NMC", "MRAM", "at-memory", "at-MRAM neural engine"),
}


def key(t):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", (t or "").lower())).strip()


def main():
    p = os.path.join(HERE, "sources.csv")
    rows = list(csv.DictReader(open(p, encoding="utf-8")))
    used = set()
    for r in rows:
        k = key(r["title"])
        hit = next((m for m in M if k.startswith(m)), None)
        rel, grp, mem, dom, note = M[hit] if hit else ("", "", "", "", "")
        if hit:
            used.add(hit)
        if not hit and r["screen"] == "include":
            rel, note = "?", "included by the automatic screen, not judged by hand"
        r.update(relevance=rel, group=grp, memory=mem, compute_domain=dom, note=note)
    unused = [m for m in M if m not in used]
    first = ["relevance", "group", "memory", "compute_domain", "note"]
    cols = first + [c for c in rows[0].keys() if c not in first]
    rank = {"core": 0, "related": 1, "?": 2, "off": 3, "": 4}
    rows.sort(key=lambda r: (rank[r["relevance"]], r["group"], -int(r["n_hits"]), r["year"]))
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    from collections import Counter
    print(Counter(r["relevance"] for r in rows))
    print(Counter(r["group"] for r in rows if r["relevance"] == "core"))
    if unused:
        print("table entries that matched no row:", unused)


if __name__ == "__main__":
    main()

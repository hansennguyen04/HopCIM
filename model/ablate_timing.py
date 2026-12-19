#!/usr/bin/env python3
"""Part A of docs/ABLATION_GATES.md (frozen at 837b835): simplified cycle rules against the RTL's cycles of every layer.

T0 is the full rule (net5 on cim_gseq, the S+DWU rule on cim_seq). Each variant changes one thing (gate, section 1):
  A1 no gather wait, A2 no engine spacing, A3 no bank release, A4 no requantisation drain, A5 no fixed latencies (cim_gseq; A5 also cim_seq),
  B1 passes x D, B2 peak MAC rate (all).
Layers outside the pass loop (ADD, pooling) keep T0's formula in every variant.
Gate V2 runs first: T0 must reproduce every frozen prediction, and the pass loop below must equal ad_sched.gseq_cycles on every layer.

usage: ablate_timing.py [--json OUT]
"""
import argparse
import hashlib
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ad_sched as ads          # noqa: E402  the pass loop, frozen at cfd1a4b
import hopcim_flow as hf        # noqa: E402
import resnet_sched as rs       # noqa: E402  the constants, frozen at b610c36

ZOO = os.path.expanduser("~/APlus_Project/ml_zoo_kws/cnn_dnn_fec0bb5/")
NETS = {  # name: (model, sequencer, the RTL's cycles of every layer, where they are recorded)
    "dscnn": (hf.SELF_CHECK_MODELS["dscnn"], "cim_seq", None, "model/dwu_rtl.json, D4_cycles.layers"),
    "resnet8": (hf.SELF_CHECK_MODELS["resnet8"], "cim_gseq", list(hf.RTL_RESNET8), "docs/NET2_RESULTS.md, N2"),
    "ad": (hf.SELF_CHECK_MODELS["ad"], "cim_gseq", list(hf.RTL_AD), "docs/AD_RESULTS.md, AD3"),
    "dnn_s": (ZOO + "dnn_s_quantized.tflite", "cim_gseq", [369, 279, 279, 63], "docs/NET4_RESULTS.md, N4"),
    "cnn_s": (ZOO + "cnn_s_quantized.tflite", "cim_gseq", [22446, 23076, 324, 102, 54], "docs/NET5_RESULTS.md, G4"),
}
FROZEN_TOTAL = {"dscnn": 67789, "ad": 2756, "dnn_s": 990, "cnn_s": 46002}      # resnet8: checked by hf.self_check() under b610c36
VARIANTS = ["T0", "A1", "A2", "A3", "A4", "A5", "B1", "B2"]
GSEQ_ONLY = {"A1", "A2", "A3", "A4"}
TILE_MACS = hf.TILE_ROWS * hf.TILE_COLS                                          # 64 x 16 per pass of D cycles


def pass_loop(positions, words, C, gather=True, spacing=True, release=True, drain=True, latencies=True):
    """ad_sched.gseq_cycles, with switches. All switches on: identical to it (checked in V2)."""
    REL, GAT, D, DONE, RQ_PER, RQ_LAT, WB, BAR, COLS = rs.REL, rs.GAT, rs.D, rs.DONE, rs.RQ_PER, rs.RQ_LAT, rs.WB, rs.BAR, ads.COLS
    drain_cycles = (COLS + RQ_PER - 1) // RQ_PER
    if not drain:                                       # A4: the end of a chain costs nothing
        DONE = RQ_LAT = WB = drain_cycles = 0
    if not latencies:                                   # A5: no fixed latencies (the drain itself stays)
        GAT = DONE = RQ_LAT = WB = BAR = 0
    R, gather_end, passes, res_free, end = len(words), -10, [], 0, 0
    for k in range(positions * R * C):
        r = k % R
        w = words[r] if gather else 0                   # A1: no word is waited for
        start = max(gather_end + 1, (passes[-2] + REL) if (release and len(passes) >= 2) else 0)   # A3: no bank release
        gather_end = start + w - 1
        p = max(gather_end + GAT + 1, (passes[-1] + D) if (spacing and passes) else 0)            # A2: no engine spacing
        passes.append(p)
        if r == R - 1:
            rq = max(p + DONE, res_free)
            res_free = rq + drain_cycles
            end = max(end, res_free + RQ_LAT + WB)
    return end + BAR


def macs_of(op):
    w = op["inputs"][1]["shape"]
    y = op["outputs"][0]["shape"]
    if op["op"] == "CONV_2D":                           # w [Co, kh, kw, Cin]
        return int(y[1] * y[2]) * int(w[0]) * int(w[1] * w[2] * w[3])
    if op["op"] == "DEPTHWISE_CONV_2D":                 # w [1, kh, kw, C]
        return int(y[1] * y[2]) * int(w[1] * w[2] * w[3])
    if op["op"] == "FULLY_CONNECTED":                   # w [Co, Cin]
        return int(w[0] * w[1])
    return 0


def compute_ops(g):
    return [op for op in g["ops"] if op["op"] not in ("RESHAPE", "SOFTMAX")]


def gseq_variants(g):
    R_ = hf.GSEQ_RULES["net5"]
    L = hf.map_gseq(g, "net5")
    ops = compute_ops(g)
    assert len(ops) == len(L)
    out = {v: [] for v in VARIANTS}
    for i, (lay, op) in enumerate(zip(L, ops)):
        first = R_["first"] if i == 0 else 0
        t0 = lay["cycles"]
        out["T0"].append(t0)
        in_loop = "words" in lay and lay["engine"].startswith("CIM")
        if not in_loop:                                  # ADD, pooling: T0's formula in every variant
            for v in VARIANTS[1:]:
                out[v].append(t0)
            continue
        pos = lay["passes"] // (lay["R"] * lay["C"])
        args = (pos, lay["words"], lay["C"])
        assert pass_loop(*args) == ads.gseq_cycles(*args) == lay["rule_cycles"], (i, lay["op"])          # V2
        extra = R_["per_layer"] + first
        out["A1"].append(pass_loop(*args, gather=False) + extra)
        out["A2"].append(pass_loop(*args, spacing=False) + extra)
        out["A3"].append(pass_loop(*args, release=False) + extra)
        out["A4"].append(pass_loop(*args, drain=False) + extra)
        out["A5"].append(pass_loop(*args, latencies=False))
        out["B1"].append(lay["passes"] * rs.D)
        out["B2"].append(math.ceil(macs_of(op) * rs.D / TILE_MACS))
    return out, [lay["op"] for lay in L]


def cim_seq_variants(g):
    L = hf.map_and_predict(g)
    ops = [op for op in g["ops"] if op["op"] in ("CONV_2D", "DEPTHWISE_CONV_2D", "FULLY_CONNECTED", "AVERAGE_POOL_2D", "ADD")]
    assert len(ops) == len(L)
    D = max(hf.D_MIN, 9)
    out = {v: [] for v in VARIANTS}
    names = []
    for lay, op in zip(L, ops):
        if lay["op"] == "AVERAGE_POOL_2D":               # fused into the previous requantisation: 0 cycles, not a layer of the RTL count
            continue
        names.append(lay["op"])
        out["T0"].append(lay["cycles"])
        for v in GSEQ_ONLY:
            out[v].append(None)
        if lay["engine"] == "DWU":
            bare = lay["chunks"]                         # groups x positions x kh x kw
            peak = math.ceil(lay["macs"] / hf.DWU_LANES)
        else:
            bare = lay["passes"] * D
            peak = math.ceil(macs_of(op) * D / TILE_MACS)
        out["A5"].append(bare)                           # the per-layer overheads set to 0
        out["B1"].append(bare)
        out["B2"].append(peak)
    return out, names


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=os.path.join(HERE, "flow_results", "ablation_timing.json"))
    a = ap.parse_args()
    gate = os.path.join(HERE, "..", "docs", "ABLATION_GATES.md")
    gsha = hashlib.sha256(open(gate, "rb").read()).hexdigest()
    frozen = open(os.path.join(HERE, "..", "docs", "ABLATION_GATES.sha256")).read().split()[0]
    assert gsha == frozen, "docs/ABLATION_GATES.md is not the frozen file"
    print(f"Part A, docs/ABLATION_GATES.md sha256 {gsha[:16]} (frozen)")

    # ---- V2: the full rule reproduces every frozen prediction
    for line in hf.self_check():
        print("V2 flow self-check:", line)
    print(f"V2 ad_sched self-check: {ads.self_check()} ResNet8 convolutions, rule = frozen prediction, rule + residuals = RTL")
    rtl_dscnn = json.load(open(os.path.join(HERE, "dwu_rtl.json")))["D4_cycles"]["layers"]
    res = dict(gate_sha256=gsha, networks={})
    for name, (path, seq, rtl, src) in NETS.items():
        g = hf.parse(path)
        out, ops = cim_seq_variants(g) if seq == "cim_seq" else gseq_variants(g)
        if rtl is None:
            rtl = rtl_dscnn
        assert len(rtl) == len(out["T0"]), (name, len(rtl), len(out["T0"]))
        if name in FROZEN_TOTAL:
            assert sum(out["T0"]) == FROZEN_TOTAL[name], (name, sum(out["T0"]))
        msha = hashlib.sha256(open(path, "rb").read()).hexdigest()
        print(f"V2 {name}: T0 {sum(out['T0'])} cycles; RTL {sum(rtl)} ({src}); pass loop = ad_sched.gseq_cycles on every layer"
              + (" (cim_seq: no pass loop)" if seq == "cim_seq" else ""))
        N = dict(model=os.path.basename(path), model_sha256=msha, sequencer=seq, rtl_source=src, ops=ops, rtl=rtl, variants={})
        for v in VARIANTS:
            c = out[v]
            if c[0] is None:
                N["variants"][v] = None
                continue
            err = [x - r for x, r in zip(c, rtl)]
            pct = [100.0 * e / r for e, r in zip(err, rtl)]
            k = max(range(len(err)), key=lambda i: abs(pct[i]))
            N["variants"][v] = dict(cycles=c, total=sum(c), error=err, error_pct=pct, total_error=sum(c) - sum(rtl),
                                    total_error_pct=100.0 * (sum(c) - sum(rtl)) / sum(rtl), worst_layer=k, worst_error=err[k],
                                    worst_error_pct=pct[k], needed=(v != "T0" and c != out["T0"]),
                                    layers_changed=[i for i in range(len(c)) if c[i] != out["T0"][i]])
        res["networks"][name] = N

    # ---- the table
    print()
    print("Total cycles and error against the RTL (worst layer in brackets); * = the variant changes at least one layer against T0")
    print(f"{'variant':8}" + "".join(f"{n:>34}" for n in NETS))
    for v in VARIANTS:
        row = f"{v:8}"
        for n in NETS:
            V = res["networks"][n]["variants"][v]
            if V is None:
                row += f"{'n/a':>34}"
                continue
            w = res["networks"][n]["ops"][V["worst_layer"]][:4]
            cell = f"{V['total']} {V['total_error_pct']:+.1f}% ({w}{V['worst_layer']} {V['worst_error_pct']:+.1f}%)" + ("*" if V["needed"] else " ")
            row += f"{cell:>34}"
        print(row)
    print()
    for n, N in res["networks"].items():
        print(f"{n} ({N['sequencer']}, {N['model']} {N['model_sha256'][:16]}), RTL every layer: {N['rtl']}")
        for v in VARIANTS:
            V = N["variants"][v]
            if V is not None:
                print(f"  {v}: {V['cycles']}  error {V['error']}  layers changed vs T0 {V['layers_changed']}")

    # ---- predictions P1 and P2 (gate section 4); reported, nothing depends on them
    gseq = [n for n in NETS if NETS[n][1] == "cim_gseq"]
    a1 = {n: res["networks"][n]["variants"]["A1"]["layers_changed"] for n in gseq}
    p1 = all(not a1[n] for n in gseq if n != "cnn_s") and a1["cnn_s"] == [0]
    b2 = {n: res["networks"][n]["variants"]["B2"]["total_error_pct"] for n in NETS}
    p2 = all(e <= -10.0 for e in b2.values())
    print()
    print(f"P1 (A1 changes only CNN-S, only c0): {'as predicted' if p1 else 'NOT as predicted'}; layers changed by A1: {a1}")
    print(f"P2 (B2 underestimates every total by >= 10 %): {'as predicted' if p2 else 'NOT as predicted'}; "
          + ", ".join(f"{n} {e:+.1f} %" for n, e in b2.items()))
    res["predictions"] = dict(P1=dict(held=p1, a1_layers_changed=a1), P2=dict(held=p2, b2_total_error_pct=b2))
    os.makedirs(os.path.dirname(a.json), exist_ok=True)
    json.dump(res, open(a.json, "w"), indent=1)
    print(f"written {os.path.relpath(a.json, os.path.join(HERE, '..'))}")


if __name__ == "__main__":
    main()

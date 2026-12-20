#!/usr/bin/env python3
"""HopCIM flow: a published TFLite int8 model in, an exact integer model, proved bounds, a CIM mapping and cycle and
energy predictions out, before any RTL (docs/FLOW.md).

  ~/venvs/kwsgate/bin/python model/hopcim_flow.py <model.tflite> [--name N] [--random N] [--real kws|cifar|none] [--real-n N]

Steps (each one reported):
  1. parse     the flatbuffer itself (TFLite's schema): operators with their padding, strides and fused activation,
               tensors with per-channel quantisation and weights;
  2. exact     an integer model of every operator with TFLite's reference arithmetic (gemmlowp SaturatingRounding-
               DoublingHighMul and RoundingDivideByPOT, from dscnn_int.py), compared tensor by tensor with TFLite's
               reference kernels (BUILTIN_REF) on random, extreme and real inputs;
  3. bounds    the largest accumulator any int8 input can produce, per layer, against TFLite's int32, the CIM engine's
               48-bit accumulators and the depthwise unit's 20-bit accumulators; requantisation multipliers and shifts;
  4. map       the layers onto HopCIM: 64 x 16 int8 tiles (128 slots, 8 used by the front-end), depthwise layers on the
               digital unit (7 channels a group) or on block-diagonal tiles; activation memory in 56-bit words;
  5. predict   cycles with the default design's sequencer rules and energy [E] with unit costs, both calibrated on the
               S+DWU RTL (model/dwu_rtl.json), for a parametric extension of the sequencer to these layer shapes.

Writes model/flow_results/<name>.json and .md. Only the configurations built in RTL (the MLPerf Tiny DS-CNN on cim_seq,
ResNet8 and the anomaly detection network on cim_gseq) are validated against RTL; every other prediction is labelled a prediction.

Two sequencers (--seq):
  cim_seq   the fixed-function sequencer of the default design (S+DWU), rules above (the default);
  cim_gseq  the descriptor-driven sequencer (ResNet8, anomaly detection). Added 2026-12-18, AFTER all of its results: it computes
            from the model file what resnet_sched.py (frozen at b610c36, before ResNet8's RTL) and ad_sched.py (frozen at cfd1a4b,
            before the anomaly detection RTL) computed with hand-written shapes. Their constants and their pass loop are imported,
            not copied; --gseq-rule picks the rule as frozen at either commit. --self-check shows that both frozen predictions
            are reproduced exactly, operation by operation.
"""
import argparse
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from dscnn_int import mbqm, quantize_multiplier, rdbp, srdhm  # noqa: E402  (TFLite's integer arithmetic, verified)

OUT_DIR = os.path.join(HERE, "flow_results")

# ---------------------------------------------------------------- HopCIM architecture (the default design, S+DWU)
TILE_ROWS, TILE_COLS, TILE_SLOTS, FE_TILES = 64, 16, 128, 8
TILES_PER_MACRO = 16                      # the energy model's default grouping (docs/ENERGY_ESTIMATE.md §6)
DWU_LANES = 7                             # depthwise unit: 7 channels a group, one tap (chunk) a cycle
DWU_ACC_BITS = 20                         # its accumulators (docs/DWU_GATES.md: |sum| <= 9 * 256 * 128 < 2^19)
ENGINE_ACC_BITS = 48                      # cim_engine ACCW
ACT_WORD_CH = 7                           # activation memory: 56-bit words, 7 channels
ACT_WORDS = 2500                          # its depth today (two buffers of 1,250 words)
# Cycle rules of the S+DWU sequencer, from its RTL (model/dwu_rtl.json, layers equal to the RTL): a CIM layer takes
# passes x D plus a fixed overhead; a depthwise layer on the unit takes groups x positions x 9 chunks + 10.
D_MIN = 8
OVH = {"conv_first": 33, "pw": 31, "fc": 83, "dw_unit": 10, "dw_cim": 23}
# Energy unit costs [E], from the S+DWU network energy (dwu_rtl.json "parts", baseline variant) and its RTL counters
D4 = dict(passes=2501, act_reads=42960, act_byte_writes=64000, requant=72012, macs=288000, cycles=67789, store_reads=369)
D4_PJ = {"CIM array": 94900.25391205066, "tile select": 91330.219008, "ACT memory": 285768.08288, "FEAT memory": 368.26426999999995,
         "requant parameters": 152023.05245324998, "requant arithmetic": 219975.4474499715, "input and result registers": 1692.3691259999998,
         "sequencer logic": 155375.1537912, "digital unit": 10925.683574400759, "store reads": 778.9883124375, "weight register": 17.574732}
ACT_READ_PJ, ACT_PW_PER_BIT = 4.3292280000000005, 13.05191285714286
ACT_WBYTE_PJ = (D4_PJ["ACT memory"] - D4["act_reads"] * ACT_READ_PJ) / D4["act_byte_writes"]   # 1.56 pJ per byte written (56-bit words)
LEAK_D4 = {"weight cells": 2.471937304347826, "other SRAM": 4.365984315625001, "CIM macro logic": 8.880320000000001, "digital logic": 4.802700000000001}
ACT_LEAK_D4 = 1.8272678000000004                         # part of "other SRAM"
ALWAYS_ON_DYN_UW = 4.2546                               # front-end, window path, audio (P0 - leakage), per second
CPU_PJ_PER_DECISION = 7400.0
HOP_S = 0.020


# ---------------------------------------------------------------- 1. parse
def parse(path):
    from tensorflow.lite.python import schema_py_generated as fb
    buf = open(path, "rb").read()
    mt = fb.ModelT.InitFromObj(fb.Model.GetRootAsModel(buf, 0))
    sg = mt.subgraphs[0]
    names = {v: k for k, v in fb.BuiltinOperator.__dict__.items() if not k.startswith("_")}
    pads = {v: k for k, v in fb.Padding.__dict__.items() if not k.startswith("_")}
    acts = {v: k for k, v in fb.ActivationFunctionType.__dict__.items() if not k.startswith("_")}

    def tensor(i):
        t = sg.tensors[i]
        q = t.quantization
        d = dict(index=i, shape=[int(s) for s in t.shape], type=int(t.type),
                 scale=None if q is None or q.scale is None else np.asarray(q.scale, np.float64),
                 zp=None if q is None or q.zeroPoint is None else np.asarray(q.zeroPoint, np.int64))
        b = mt.buffers[t.buffer].data
        if b is not None and len(b):
            dt = {9: np.int8, 2: np.int32, 3: np.uint8, 4: np.int64, 7: np.int16}[int(t.type)]
            d["data"] = np.frombuffer(np.asarray(b, np.uint8).tobytes(), dt).reshape(d["shape"]).astype(np.int64)
        return d

    ops = []
    for op in sg.operators:
        code = mt.operatorCodes[op.opcodeIndex]
        name = names[max(code.builtinCode, code.deprecatedBuiltinCode)]
        o = op.builtinOptions
        opt = {}
        if o is not None:
            for k in ("padding", "strideH", "strideW", "filterHeight", "filterWidth", "fusedActivationFunction",
                      "depthMultiplier", "dilationHFactor", "dilationWFactor", "keepNumDims", "weightsFormat"):
                if hasattr(o, k):
                    opt[k] = getattr(o, k)
            if "padding" in opt:
                opt["padding"] = pads[opt["padding"]]
            if "fusedActivationFunction" in opt:
                opt["act"] = acts[opt.pop("fusedActivationFunction")]
        ops.append(dict(op=name, opt=opt, inputs=[tensor(i) for i in op.inputs if i >= 0], outputs=[tensor(i) for i in op.outputs]))
    return dict(ops=ops, input=tensor(sg.inputs[0]), output=tensor(sg.outputs[0]))


# ---------------------------------------------------------------- 2. exact integer model
def act_range(act, y):
    zo, so = int(y["zp"][0]), float(y["scale"][0])
    lo, hi = -128, 127
    if act == "RELU":
        lo = max(lo, zo)
    elif act == "RELU6":
        lo, hi = max(lo, zo), min(hi, zo + int(round(6.0 / so)))
    elif act == "RELU_N1_TO_1":
        lo, hi = max(lo, zo + int(round(-1.0 / so))), min(hi, zo + int(round(1.0 / so)))
    elif act not in (None, "NONE"):
        raise NotImplementedError(act)
    return lo, hi


def out_pad(n, k, s, padding):
    if padding == "SAME":
        o = -(-n // s)
        return o, max((o - 1) * s + k - n, 0) // 2
    return (n - k) // s + 1, 0


def requant_params(x, w, y, n):
    """Per-output-channel (q, shift) as TFLite computes them; per-tensor weight scales are broadcast to n channels."""
    s_in, s_out = float(x["scale"][0]), float(y["scale"][0])
    sw = w["scale"] if len(w["scale"]) > 1 else np.full(n, w["scale"][0])
    qs = [quantize_multiplier(float(s_in * float(s) / s_out)) for s in sw]
    return np.array([q for q, _ in qs], np.int64), np.array([s for _, s in qs], np.int64)


def conv_like(x, op, depthwise):
    xi, wt, bt = op["inputs"][:3]
    y = op["outputs"][0]
    o = op["opt"]
    assert o.get("dilationHFactor", 1) == 1 and o.get("dilationWFactor", 1) == 1, "dilation"
    w = wt["data"]
    if depthwise:
        assert o.get("depthMultiplier", 1) == 1, "depth multiplier"
        _, kh, kw, c = w.shape
    else:
        co, kh, kw, ci = w.shape
    H, W, C = x.shape
    sh, sw = o["strideH"], o["strideW"]
    Ho, ph = out_pad(H, kh, sh, o["padding"])
    Wo, pw = out_pad(W, kw, sw, o["padding"])
    zin = int(xi["zp"][0])
    xp = np.zeros((H + kh + sh * Ho, W + kw + sw * Wo, C), np.int64)
    xp[ph:ph + H, pw:pw + W] = x - zin
    cout = c if depthwise else co
    acc = np.zeros((Ho, Wo, cout), np.int64)
    for fy in range(kh):
        for fx in range(kw):
            patch = xp[fy: fy + sh * Ho: sh, fx: fx + sw * Wo: sw]
            acc += patch * w[0, fy, fx] if depthwise else patch @ w[:, fy, fx, :].T
    acc += bt["data"]
    q, s = requant_params(xi, wt, y, cout)
    lo, hi = act_range(o.get("act"), y)
    return np.clip(mbqm(acc, q, s) + int(y["zp"][0]), lo, hi), acc


def fully_connected(x, op):
    xi, wt, bt = op["inputs"][:3]
    y = op["outputs"][0]
    w = wt["data"]
    acc = w @ (x.reshape(-1) - int(xi["zp"][0])) + (bt["data"] if bt is not None and "data" in bt else 0)
    q, s = requant_params(xi, wt, y, w.shape[0])
    lo, hi = act_range(op["opt"].get("act"), y)
    return np.clip(mbqm(acc, q, s) + int(y["zp"][0]), lo, hi), acc


def avg_pool(x, op):
    o = op["opt"]
    kh, kw, sh, sw = o["filterHeight"], o["filterWidth"], o["strideH"], o["strideW"]
    H, W, C = x.shape
    Ho, ph = out_pad(H, kh, sh, o["padding"])
    Wo, pw = out_pad(W, kw, sw, o["padding"])
    out = np.zeros((Ho, Wo, C), np.int64)
    for i in range(Ho):
        for j in range(Wo):
            y0, x0 = i * sh - ph, j * sw - pw
            win = x[max(y0, 0):min(y0 + kh, H), max(x0, 0):min(x0 + kw, W)].reshape(-1, C)
            acc, n = win.sum(0), win.shape[0]
            out[i, j] = np.where(acc > 0, (acc + n // 2) // n, -((-(acc - n // 2)) // n))   # C++ truncation
    lo, hi = act_range(o.get("act"), op["outputs"][0])
    return np.clip(out, lo, hi)


def add(a, b, op):
    x1, x2 = op["inputs"][:2]
    y = op["outputs"][0]
    s1, s2, so = float(x1["scale"][0]), float(x2["scale"][0]), float(y["scale"][0])
    twice = 2 * max(s1, s2)
    q1, e1 = quantize_multiplier(s1 / twice)
    q2, e2 = quantize_multiplier(s2 / twice)
    qo, eo = quantize_multiplier(twice / ((1 << 20) * so))
    ra = rdbp(srdhm((a - int(x1["zp"][0])) << 20, q1), -e1)
    rb = rdbp(srdhm((b - int(x2["zp"][0])) << 20, q2), -e2)
    lo, hi = act_range(op["opt"].get("act"), y)
    return np.clip(rdbp(srdhm(ra + rb, qo), -eo) + int(y["zp"][0]), lo, hi)


def forward(g, x0):
    """x0: int8 input in the model's input shape. Returns {tensor index: int64 array}, stopping before SOFTMAX."""
    v = {g["input"]["index"]: np.asarray(x0, np.int64).reshape(g["input"]["shape"])}
    for op in g["ops"]:
        ins = [v.get(t["index"]) for t in op["inputs"]]
        t_out = op["outputs"][0]
        name = op["op"]
        if name in ("CONV_2D", "DEPTHWISE_CONV_2D"):
            r, _ = conv_like(ins[0].reshape(ins[0].shape[-3:]), op, name == "DEPTHWISE_CONV_2D")
        elif name == "FULLY_CONNECTED":
            r, _ = fully_connected(ins[0], op)
        elif name == "AVERAGE_POOL_2D":
            r = avg_pool(ins[0].reshape(ins[0].shape[-3:]), op)
        elif name == "ADD":
            r = add(ins[0].reshape(t_out["shape"]), ins[1].reshape(t_out["shape"]), op)
        elif name == "RESHAPE":
            r = ins[0]
        elif name == "SOFTMAX":
            break
        else:
            raise NotImplementedError(name)
        v[t_out["index"]] = np.asarray(r, np.int64).reshape(t_out["shape"])
    return v


def check(path, g, inputs):
    import tensorflow as tf
    it = tf.lite.Interpreter(model_path=path, experimental_op_resolver_type=tf.lite.experimental.OpResolverType.BUILTIN_REF,
                             experimental_preserve_all_tensors=True)
    it.allocate_tensors()
    inp = it.get_input_details()[0]
    outs = [(op["op"], op["outputs"][0]["index"]) for op in g["ops"] if op["op"] not in ("RESHAPE", "SOFTMAX")]
    bad = {t: 0 for _, t in outs}
    cls_diff = 0
    for x in inputs:
        v = forward(g, x)
        it.set_tensor(inp["index"], np.asarray(x, np.int8).reshape(inp["shape"]))
        it.invoke()
        for _, t in outs:
            bad[t] += int(not np.array_equal(v[t].ravel(), it.get_tensor(t).astype(np.int64).ravel()))
        last = outs[-1][1]
        cls_diff += int(np.argmax(v[last].ravel()) != np.argmax(it.get_tensor(g["output"]["index"]).ravel()))
    return [dict(op=n, tensor=t, wrong=bad[t]) for n, t in outs], cls_diff


# ---------------------------------------------------------------- 3. bounds
def bounds(g):
    rows = []
    for op in g["ops"]:
        if op["op"] not in ("CONV_2D", "DEPTHWISE_CONV_2D", "FULLY_CONNECTED"):
            continue
        xi, wt, bt = op["inputs"][:3]
        zin = int(xi["zp"][0])
        xmax = max(127 - zin, zin + 128)                     # largest |x - zin| for int8 x
        w = wt["data"]
        if op["op"] == "DEPTHWISE_CONV_2D":
            wsum = np.abs(w[0]).reshape(-1, w.shape[-1]).sum(0)
        else:
            wsum = np.abs(w.reshape(w.shape[0], -1)).sum(1)
        braw = bt["data"].astype(np.int64) if bt is not None and "data" in bt else np.zeros(1, np.int64)
        b = np.abs(braw)
        prod = xmax * wsum
        # exact reachable range of accumulator + bias for independent int8 inputs: each product at its own extreme of x - zin
        W2 = w[0].reshape(-1, w.shape[-1]).T if op["op"] == "DEPTHWISE_CONV_2D" else w.reshape(w.shape[0], -1)
        W2 = W2.astype(np.int64)
        lo_x, hi_x = -128 - zin, 127 - zin
        r_hi = int((np.maximum(W2 * hi_x, W2 * lo_x).sum(1) + braw).max())
        r_lo = int((np.minimum(W2 * hi_x, W2 * lo_x).sum(1) + braw).min())
        tot = prod + b
        bits = int(math.ceil(math.log2(float(tot.max()) + 1))) + 1
        y = op["outputs"][0]
        q, s = requant_params(xi, wt, y, len(np.atleast_1d(wsum)))
        r = dict(op=op["op"], out=y["shape"], x_minus_zp_bits=int(math.ceil(math.log2(xmax + 1))) + 1, acc_max=int(tot.max()), acc_bits=bits,
                 int32_ok=bits <= 32, engine48_ok=bits <= ENGINE_ACC_BITS, q_min=int(q.min()), q_max=int(q.max()),
                 shift_min=int(s.min()), shift_max=int(s.max()), act=op["opt"].get("act"),
                 acc_reach=[r_lo, r_hi], acc_reach_bits=max(r_hi, -r_lo).bit_length() + 1)
        if op["op"] == "DEPTHWISE_CONV_2D":
            pb = int(math.ceil(math.log2(float(prod.max()) + 1))) + 1
            r.update(dwu_products_bits=pb, dwu20_ok=pb <= DWU_ACC_BITS)
        rows.append(r)
    return rows


# ---------------------------------------------------------------- 4. map and 5. predict
def valid_taps(H, W, kh, kw, sh, sw, padding):
    Ho, ph = out_pad(H, kh, sh, padding)
    Wo, pw = out_pad(W, kw, sw, padding)
    vy = sum(1 for i in range(Ho) for f in range(kh) if 0 <= i * sh - ph + f < H)
    vx = sum(1 for j in range(Wo) for f in range(kw) if 0 <= j * sw - pw + f < W)
    return vy * vx


def map_and_predict(g, dw_on_unit=True):
    layers, first = [], True
    act_peak = 0
    prev_bytes = int(np.prod(g["input"]["shape"]))
    for k, op in enumerate(g["ops"]):
        name = op["op"]
        if name not in ("CONV_2D", "DEPTHWISE_CONV_2D", "FULLY_CONNECTED", "AVERAGE_POOL_2D", "ADD"):
            continue
        x, y = op["inputs"][0], op["outputs"][0]
        L = dict(op=name, in_shape=x["shape"], out_shape=y["shape"])
        xs = x["shape"][-3:] if len(x["shape"]) == 4 else [1, 1, x["shape"][-1]]
        ys = y["shape"][-3:] if len(y["shape"]) == 4 else [1, 1, y["shape"][-1]]
        H, W, C = xs
        Ho, Wo, Co = ys
        pos = Ho * Wo
        out_bytes = Ho * Wo * Co
        nxt = g["ops"][k + 1]["op"] if k + 1 < len(g["ops"]) else None
        D = max(D_MIN, 9)                                   # inputs are x - zp: 9-bit signed
        if name in ("CONV_2D", "FULLY_CONNECTED"):
            w = op["inputs"][1]["shape"]
            rows = int(np.prod(w[1:])) if name == "CONV_2D" else w[1]
            R, Cc = -(-rows // TILE_ROWS), -(-Co // TILE_COLS)
            passes = pos * R * Cc
            kind = "fc" if name == "FULLY_CONNECTED" else ("conv_first" if first else ("pw" if w[1] == w[2] == 1 else "conv"))
            ovh = OVH.get(kind, OVH["pw"])
            L.update(engine="CIM", rows=rows, R=R, C=Cc, tiles=R * Cc, passes=passes, cycles=passes * D + ovh,
                     act_reads=0 if first or name == "FULLY_CONNECTED" else pos * -(-C // ACT_WORD_CH),
                     requant=out_bytes, rule=f"passes x {D} + {ovh}")
        elif name == "DEPTHWISE_CONV_2D":
            o = op["opt"]
            kh, kw = op["inputs"][1]["shape"][1:3]
            groups = -(-C // DWU_LANES)
            vt = valid_taps(H, W, kh, kw, o["strideH"], o["strideW"], o["padding"])
            if dw_on_unit:
                L.update(engine="DWU", groups=groups, chunks=groups * pos * kh * kw, macs=pos * C * kh * kw, tiles=0, passes=0,
                         cycles=groups * pos * kh * kw + OVH["dw_unit"], act_reads=vt * groups, requant=out_bytes,
                         rule=f"{groups} groups x {pos} positions x {kh * kw} chunks + 10",
                         unit_supports=(kh, kw) == (3, 3) and o["strideH"] == o["strideW"] == 1)
            else:
                tiles = groups
                L.update(engine="CIM (block-diagonal)", tiles=tiles, passes=pos * tiles, cycles=pos * tiles * D + OVH["dw_cim"],
                         act_reads=vt * groups, requant=out_bytes, rule=f"passes x {D} + 23")
        elif name == "AVERAGE_POOL_2D":
            L.update(engine="fused into the previous layer's requantisation", tiles=0, passes=0, cycles=0, act_reads=0, requant=0)
        elif name == "ADD":
            L.update(engine="unsupported by cim_seq (cim_gseq has it)", tiles=0, passes=0, cycles=None, act_reads=None, requant=out_bytes)
        writes = 0 if (nxt == "AVERAGE_POOL_2D" or name in ("AVERAGE_POOL_2D", "FULLY_CONNECTED")) else out_bytes
        L["act_byte_writes"] = writes
        L["act_words_out"] = pos * -(-Co // ACT_WORD_CH)
        act_peak = max(act_peak, (prev_bytes if not first else 0) + out_bytes)
        prev_bytes = out_bytes
        first = False
        layers.append(L)
    return layers


def summarise(layers, name):
    net_tiles = sum(L["tiles"] for L in layers)
    tiles = net_tiles + FE_TILES
    word_peak = max(L["act_words_out"] for L in layers)
    cyc = [L["cycles"] for L in layers]
    cycles = None if any(c is None for c in cyc) else int(sum(cyc))
    cnt = dict(passes=sum(L["passes"] for L in layers), act_reads=sum(L.get("act_reads") or 0 for L in layers),
               act_byte_writes=sum(L["act_byte_writes"] for L in layers), requant=sum(L.get("requant") or 0 for L in layers),
               macs=sum(L.get("macs", 0) for L in layers), groups=sum(L.get("groups", 0) for L in layers))
    # energy per inference [E]: unit costs calibrated on S+DWU
    u = D4_PJ
    e = {"CIM array + tile select": (u["CIM array"] + u["tile select"] + u["input and result registers"]) / D4["passes"] * cnt["passes"],
         "ACT memory": cnt["act_reads"] * ACT_READ_PJ + cnt["act_byte_writes"] * ACT_WBYTE_PJ,
         "requantisation": (u["requant parameters"] + u["requant arithmetic"]) / D4["requant"] * cnt["requant"],
         "sequencer logic": (u["sequencer logic"] / D4["cycles"] * cycles) if cycles else None,
         "digital unit": u["digital unit"] / D4["macs"] * cnt["macs"] + (u["store reads"] + u["weight register"]) / 369 * (9 + 9 * cnt["groups"]),
         "FEAT memory": u["FEAT memory"]}
    e_net = None if e["sequencer logic"] is None else sum(e.values())
    macros = math.ceil(tiles / TILES_PER_MACRO)
    leak = dict(LEAK_D4)
    leak["weight cells"] = LEAK_D4["weight cells"] / 29 * tiles
    leak["CIM macro logic"] = LEAK_D4["CIM macro logic"] / 2 * macros
    act_words = max(ACT_WORDS, 2 * word_peak)
    leak["other SRAM"] = LEAK_D4["other SRAM"] - ACT_LEAK_D4 + act_words * 56 * ACT_PW_PER_BIT * 1e-6
    pw = {}
    if e_net is not None:
        for k in (1, 2, 16):
            pw[k] = sum(leak.values()) + ALWAYS_ON_DYN_UW + (e_net + CPU_PJ_PER_DECISION) / (HOP_S * k) * 1e-6
    fits = dict(tiles=tiles <= TILE_SLOTS, act=2 * word_peak <= ACT_WORDS,
                dwu=all(L.get("unit_supports", True) for L in layers if L["op"] == "DEPTHWISE_CONV_2D"),
                ops=all(L["cycles"] is not None for L in layers))
    worst_hop = None if cycles is None else cycles + 7516 + 4719 - 4
    fmin = None if worst_hop is None else next((m * 1.024 for m in range(1, 40) if worst_hop <= 20480 * m), None)
    return dict(name=name, tiles_network=net_tiles, tiles_total=tiles, macros=macros, act_words_peak_tensor=word_peak,
                counts=cnt, cycles=cycles, worst_hop=worst_hop, fmin_mhz=fmin, energy_pj=e, energy_nj=None if e_net is None else e_net / 1000,
                leak_uw=leak, power_uw=pw, fits=fits, max_layer_tiles=max(L["tiles"] for L in layers))


# ---------------------------------------------------------------- 4b and 5b. map and predict for cim_gseq
GSEQ_WORD_CH = 8                          # cim_gseq's ACT memory: 64-bit words, 8 int8 channels
GSEQ_TILES = 128                          # tile slots of the board builds (no front-end tiles reserved)
# The rule as frozen with each network's gates. b610c36: docs/NET2_GATES.md (ResNet8), model/resnet_sched.py. cfd1a4b: docs/AD_GATES.md,
# model/ad_sched.py: a fully connected layer is a 1 x 1 convolution on a 1 x 1 map (dense mode), and two residuals measured on ResNet8's
# RTL are added to every convolution or dense layer: +1 cycle, and +9 once per run (fetching the first record). ADD and pooling keep
# b610c36's rule in both (ResNet8's RTL showed -2 per ADD; that residual was never frozen into a rule and is not applied).
# net4 (docs/NET4_GATES.md, frozen with it): cfd1a4b with the dense mode's word count as the RTL gathers it (rtl/cim_gseq.sv: one code per
# layer; docs/NET4_FEASIBILITY.md section 2). Same cycles as cfd1a4b on every layer of ResNet8 and the anomaly detection network.
# net5 (docs/NET5_GATES.md, frozen with it): net4, unchanged for every convolution the first mode runs, plus the general convolution mode of
# docs/NET5_DESIGN.md for the others (rectangular kernels and maps, a stride per axis, VALID padding). Its row tiles gather one word per tap
# for a map of one channel (bytes, 64 taps a row tile), else the words per pixel as stored (2 per column tile of the layer that wrote it);
# a dense layer after it reads the map as stored, padded channels included. The pass loop and its constants are not changed.
# proved (docs/FORMAL_NET2_PLAN.md, 2026-12-20): net5 with the RTL's own cycles for an addition (elements / 2 + 14) and for the final layer after a pooling
# (64 inputs, up to 10 outputs: 42). Both constants were read from the finished RTL, so this rule is not a prediction made before it.
GSEQ_RULES = {"b610c36": dict(per_layer=0, first=0, fc="allowance"),
              "cfd1a4b": dict(per_layer=1, first=9, fc="dense"),
              "net4": dict(per_layer=1, first=9, fc="dense", dense_words="rtl"),
              "net5": dict(per_layer=1, first=9, fc="dense", dense_words="rtl", gconv=True),
              "proved": dict(per_layer=1, first=9, fc="dense", dense_words="rtl", gconv=True, add=14, final=42)}
GSEQ_RULE_LATEST = "net4"


def dense_code(n_in):
    """The RTL's input-size code of a dense layer: 0, 1, 2 for one row tile of up to 8, 16, 32 inputs (1, 2, 4 words), else 3 (8 words a tile)."""
    return 0 if n_in <= 8 else 1 if n_in <= 16 else 2 if n_in <= 32 else 3


def dense_words_rtl(n_in):
    return [(1, 2, 4, 8)[dense_code(n_in)]] * -(-n_in // TILE_ROWS)


def gseq_words(rows, cin):
    """ACT words gathered for each row tile of a layer: the distinct (tap, 8-channel word) pairs among its rows (rows are tap-major,
    cin per tap). Equals resnet_sched.conv_cycles's word counts and ad_sched.dense's (checked in self_check)."""
    return [len({(x // cin, (x % cin) // GSEQ_WORD_CH) for x in range(lo, min(lo + TILE_ROWS, rows))}) for lo in range(0, rows, TILE_ROWS)]


def gseq_conv_first_mode(op):
    """True if cim_gseq's first convolution mode runs this CONV_2D (rtl/cim_gseq.sv header): K x K with K 1 or 3, one stride 1 or 2,
    SAME padding, Cin 3, 16, 32 or 64, Cout 16, 32 or 64, square maps of 8, 16 or 32."""
    o, (H, W, _), (co, kh, kw, ci) = op["opt"], op["inputs"][0]["shape"][-3:], op["inputs"][1]["shape"]
    return (kh == kw and kh in (1, 3) and o["strideH"] == o["strideW"] and o["strideH"] in (1, 2) and o["padding"] == "SAME"
            and ci in (3, 16, 32, 64) and co in (16, 32, 64) and H == W and H in (8, 16, 32))


def gconv_geometry(op, stored_ch):
    """The general convolution mode (docs/NET5_DESIGN.md) for one CONV_2D whose input map holds stored_ch bytes per pixel in ACT (1 for a
    map of one channel, written as bytes; else 8 per word). Rows are tap-major: one row per tap in byte mode, 8 x words per pixel per tap
    otherwise; taps in raster order (fy, then fx)."""
    o, x, y = op["opt"], op["inputs"][0], op["outputs"][0]
    H, W, _ = x["shape"][-3:]
    Ho, Wo, _ = y["shape"][-3:]
    co, kh, kw, ci = op["inputs"][1]["shape"]
    byte = stored_ch == 1
    wpp = 0 if byte else stored_ch // GSEQ_WORD_CH
    bpp = 1 if byte else stored_ch
    nt = TILE_ROWS if byte else TILE_ROWS // stored_ch
    taps = kh * kw
    R = -(-taps // nt)
    Cc = next((c for c in (1, 2, 4) if TILE_COLS * c >= co), None)
    sy, sx = o["strideH"], o["strideW"]
    pad = (out_pad(H, kh, sy, o["padding"])[1], out_pad(W, kw, sx, o["padding"])[1])
    last = ((Ho - 1) * sy + kh - 1) * W * bpp + ((Wo - 1) * sx + kw - 1) * bpp + bpp - 1          # last byte read
    return dict(H=H, W=W, Ho=Ho, Wo=Wo, kh=kh, kw=kw, sy=sy, sx=sx, ci=ci, co=co, byte=byte, wpp=wpp, bpp=bpp, nt=nt, taps=taps, R=R, C=Cc,
                words=[min(nt, taps - nt * r) * max(wpp, 1) for r in range(R)], SX=sx * bpp, SY=sy * W * bpp, FY=W * bpp, last_byte=last,
                mode=0 if byte else {1: 1, 2: 2, 4: 3, 8: 4}.get(wpp), pad=pad, out_ch=TILE_COLS * Cc if Cc else None)


def map_gseq(g, rule=GSEQ_RULE_LATEST):
    import resnet_sched as rs                                # frozen at b610c36: constants
    from ad_sched import gseq_cycles                         # frozen at cfd1a4b: the pass loop of resnet_sched.conv_cycles, words as input
    R_ = GSEQ_RULES[rule]
    layers = []
    stored = {g["input"]["index"]: None}                     # net5: tensor -> (positions, bytes per position as stored in ACT), if not packed
    for op in g["ops"]:
        name = op["op"]
        if name == "RESHAPE":
            stored[op["outputs"][0]["index"]] = stored.get(op["inputs"][0]["index"])
            continue
        if name == "SOFTMAX":
            continue
        x, y = op["inputs"][0], op["outputs"][0]
        H, W, C = x["shape"][-3:] if len(x["shape"]) == 4 else [1, 1, x["shape"][-1]]
        Ho, Wo, Co = y["shape"][-3:] if len(y["shape"]) == 4 else [1, 1, y["shape"][-1]]
        L = dict(op=name, in_shape=x["shape"], out_shape=y["shape"], tiles=0, passes=0)
        first = R_["first"] if not layers else 0
        if name == "CONV_2D" and R_.get("gconv") and not gseq_conv_first_mode(op):
            lay = stored.get(x["index"])
            G = gconv_geometry(op, lay[1] if lay else (1 if C == 1 else None))
            base = gseq_cycles(Ho * Wo, G["words"], G["C"])
            L.update(engine="CIM (general convolution mode)", rows=G["taps"] * (1 if G["byte"] else G["bpp"]), R=G["R"], C=G["C"],
                     tiles=G["R"] * G["C"], passes=Ho * Wo * G["R"] * G["C"], words=G["words"], rule_cycles=base,
                     cycles=base + R_["per_layer"] + first, gconv=G,
                     rule=f"pass loop ({Ho * Wo} positions, words {min(G['words'])}{'..' + str(max(G['words'])) if len(set(G['words'])) > 1 else ''}"
                          f" per row tile, C {G['C']}) + {R_['per_layer'] + first}")
            stored[y["index"]] = (Ho * Wo, G["out_ch"])
            layers.append(L)
            continue
        if name == "FULLY_CONNECTED" and R_.get("final") and layers and layers[-1]["op"] == "AVERAGE_POOL_2D" and op["inputs"][1]["shape"][1] == 64 and Co <= 10:
            L.update(engine="CIM (final layer)", rows=64, R=1, C=1, tiles=1, passes=1, words=[8], cycles=R_["final"] + first, rule="42")
        elif name == "CONV_2D" or (name == "FULLY_CONNECTED" and R_["fc"] == "dense"):
            w = op["inputs"][1]["shape"]                     # conv [Co, kh, kw, Cin]; FC [Co, Cin]
            rows, cin = int(np.prod(w[1:])), w[-1]
            lay = stored.get(x["index"]) if name == "FULLY_CONNECTED" and R_.get("gconv") else None
            if lay:                                          # net5: a flattened map, read as stored (padded channels included)
                rows = cin = lay[0] * lay[1]
                L["act_input"] = dict(positions=lay[0], stored_channels=lay[1])
            words = dense_words_rtl(rows) if name == "FULLY_CONNECTED" and R_.get("dense_words") == "rtl" else gseq_words(rows, cin)
            R, Cc = len(words), -(-Co // TILE_COLS)
            base = gseq_cycles(Ho * Wo, words, Cc)
            L.update(engine="CIM" + (" (dense mode)" if name == "FULLY_CONNECTED" else ""), rows=rows, R=R, C=Cc, tiles=R * Cc,
                     passes=Ho * Wo * R * Cc, words=words, rule_cycles=base, cycles=base + R_["per_layer"] + first,
                     rule=f"pass loop ({Ho * Wo} positions, words {min(words)}{'..' + str(max(words)) if len(set(words)) > 1 else ''} per row tile, C {Cc})"
                          + (f" + {R_['per_layer'] + first}" if R_["per_layer"] + first else ""))
        elif name == "FULLY_CONNECTED":                      # b610c36: one gathered vector, one pass, its requantisation
            n_in = op["inputs"][1]["shape"][1]
            ok = n_in <= TILE_ROWS and Co <= TILE_COLS
            c = (1 + -(-n_in // GSEQ_WORD_CH) + rs.GAT + rs.D + rs.DONE + -(-Co // rs.RQ_PER) + rs.RQ_LAT + rs.WB + rs.BAR) if ok else None
            L.update(engine="CIM (FC allowance)", rows=n_in, R=1, C=1, tiles=1, passes=1, cycles=None if c is None else c + first,
                     rule="1 + words + GAT + D + DONE + results/2 + RQ_LAT + WB + BAR" if ok else "not in this rule: more than one tile")
        elif name == "ADD":
            n = Ho * Wo * Co
            more = R_.get("add", rs.ADD_LAT + rs.BAR)
            L.update(engine="adder", elements=n, cycles=-(-n // rs.ADD_LANES) + more + first, rule="elements / 2 + " + ("14" if "add" in R_ else "12 + 4"))
        elif name == "AVERAGE_POOL_2D":
            n = H * W * -(-C // GSEQ_WORD_CH)
            L.update(engine="pool", words=n, cycles=n + rs.POOL_LAT + rs.BAR + first, rule="input words + 10 + 4")
        else:
            L.update(engine="not supported by cim_gseq", cycles=None)
        layers.append(L)
    return layers


def summarise_gseq(layers, name, rule):
    cyc = [L["cycles"] for L in layers]
    net = sum(L["tiles"] for L in layers)
    return dict(name=name, seq="cim_gseq", rule=rule, tiles_network=net, tiles_total=net, max_layer_tiles=max(L["tiles"] for L in layers),
                passes=sum(L["passes"] for L in layers), cycles=None if None in cyc else int(sum(cyc)),
                fits=dict(tiles=net <= GSEQ_TILES, ops=None not in cyc), energy_nj=None,
                energy_note="no energy model for cim_gseq (the unit costs are calibrated on cim_seq only)")


def emit_dense(g, layers, outdir, model_path=None, rule=GSEQ_RULE_LATEST):
    """The hardware program of a network for cim_gseq, as the CPU or a bench writes it: weight tiles (tiles.hex), parameter entries (params.hex:
    bias, multiplier, right shift), layer records (desc.hex), and a layer table for a generic bench (net.hex) and for people (prog.json).
    Fully connected layers use the dense mode; from rule net5 on, convolutions the first mode cannot run use the general convolution mode
    (docs/NET5_DESIGN.md). The dense layout is model/gen_ad_vectors.py's (self_check compares them). Every limit of the RTL is checked
    (rtl/cim_gseq.sv, docs/NET5_DESIGN.md); a network outside them is refused, not approximated."""
    import hashlib
    ops = [o for o in g["ops"] if o["op"] not in ("RESHAPE", "SOFTMAX")]
    if len(ops) != len(layers) or not all(o["op"] == "FULLY_CONNECTED" or "gconv" in L for o, L in zip(ops, layers)):
        raise ValueError("emit: only fully connected layers (dense mode) and, from rule net5, convolutions in the general convolution mode")
    if len(ops) > 15:
        raise ValueError("emit: at most 15 layers in one run (nops is 4 bits)")
    gc = any("gconv" in L for L in layers)
    latch = 24                                                # the result latch keeps 24 bits of each sum (rtl/cim_gseq.sv, lat)
    rmax = 63 if GSEQ_RULES[rule].get("gconv") else 15
    acc_bits = {i: r["acc_reach_bits"] for i, r in enumerate(bounds(g))}      # exact reachable range, signs included
    ntiles, nent = sum(L["tiles"] for L in layers), sum(TILE_COLS * L["C"] for L in layers)
    tiles = np.zeros((ntiles, TILE_ROWS, TILE_COLS), np.int8)
    prm = np.zeros((nent, 3), np.int64)
    desc, table, base, entry = [], [], 0, 0
    n_first = int(np.prod(ops[0]["inputs"][0]["shape"]))
    for k, (op, L) in enumerate(zip(ops, layers)):
        x, wt, bt = op["inputs"][:3]
        y = op["outputs"][0]
        w = wt["data"]
        n_out = w.shape[0]
        b = bt["data"] if bt is not None and "data" in bt else np.zeros(n_out, np.int64)
        q, s = requant_params(x, wt, y, n_out)
        act = op["opt"].get("act") or "NONE"
        R, C = L["R"], L["C"]
        G = L.get("gconv")
        n_in = G["taps"] * G["ci"] if G else (L["act_input"]["positions"] * L["act_input"]["stored_channels"] if "act_input" in L else w.shape[1])
        n_store = G["Ho"] * G["Wo"] * G["out_ch"] if G else n_out          # bytes the layer writes to ACT, as stored
        lim = {f"row tiles <= {rmax}": R <= rmax, "column tiles <= 63": C <= 63, "tile base < 512": base + R * C <= 512,
               "parameter entries <= 2048": entry + TILE_COLS * C <= 2048, "activation NONE or RELU": act in ("NONE", "RELU"),
               "right shift 0..15": bool(((s <= 0) & (s >= -15)).all()), "bias in 24 bits": bool((np.abs(b) < 1 << 23).all()),
               "multiplier in 31 bits": bool(((q >= 0) & (q < 1 << 31)).all()), "vector in one ACT bank": max(n_in, n_store) <= 2048 * GSEQ_WORD_CH,
               f"accumulator bound in the {latch}-bit result latch": acc_bits[k] <= latch}
        if G:
            lim.update({"VALID padding": G["pad"] == (0, 0), "taps <= 64": G["taps"] <= 64, "kernel width <= 16": G["kw"] <= 16,
                        "output map <= 64 x 64, <= 1,024 positions": G["Ho"] <= 64 and G["Wo"] <= 64 and G["Ho"] * G["Wo"] <= 1024,
                        "column tiles 1, 2 or 4": C in (1, 2, 4), "words per pixel 1, 2, 4 or 8 (or bytes)": G["mode"] is not None,
                        "channels fit the words per pixel": G["byte"] and G["ci"] == 1 or (not G["byte"] and G["ci"] <= G["bpp"]),
                        "reads inside one ACT bank": G["last_byte"] < 2048 * GSEQ_WORD_CH, "strides in 14 bits": max(G["SX"], G["SY"], G["FY"]) < 1 << 14})
        bad = [k2 for k2, v in lim.items() if not v]
        if bad:
            raise ValueError(f"emit: layer {k} outside the RTL's limits: {bad}")
        full = np.zeros((TILE_ROWS * R, TILE_COLS * C), np.int8)
        if G:                                                 # rows: tap-major; one row per tap in byte mode, else bpp rows per tap
            for t in range(G["taps"]):
                fy, fx = divmod(t, G["kw"])
                r0 = (t // G["nt"]) * TILE_ROWS + (t % G["nt"]) * (1 if G["byte"] else G["bpp"])
                full[r0:r0 + G["ci"], :n_out] = w[:, fy, fx, :].T
        elif "act_input" in L:                                # a flattened map as stored: row = position x stored channels + channel
            P, Cs = L["act_input"]["positions"], L["act_input"]["stored_channels"]
            Cr = w.shape[1] // P
            for pos in range(P):
                full[pos * Cs:pos * Cs + Cr, :n_out] = w[:, pos * Cr:(pos + 1) * Cr].T
        else:
            full[:w.shape[1], :n_out] = w.T
        for r in range(R):
            for c in range(C):
                tiles[base + r * C + c] = full[TILE_ROWS * r:TILE_ROWS * (r + 1), TILE_COLS * c:TILE_COLS * (c + 1)]
        prm[entry:entry + n_out] = np.stack([b, q, -s], 1)
        relu, src, dst = int(act == "RELU"), k % 2, 1 - k % 2   # two ACT banks in turn; the input is in bank 0
        zin, zout = int(x["zp"][0]), int(y["zp"][0])
        w6 = (C << 1) | (base << 7) | ((entry // 16) << 16) | ((R >> 4) << 23)
        if G:
            desc.append([(src << 8) | (dst << 10) | (relu << 12) | ((TILE_COLS * C - 1) << 13) | ((R & 15) << 19),
                         ((zin & 255) << 8) | ((zout & 255) << 16), G["SX"], G["SY"], G["FY"], 0, w6 | (1 << 25),
                         (G["Wo"] - 1) | ((G["Ho"] - 1) << 6) | ((G["taps"] - 1) << 12) | ((G["kw"] - 1) << 18) | (G["mode"] << 22)])
            code = None
        else:
            code = dense_code(n_in)
            desc.append([(code << 4) | (src << 8) | (dst << 10) | (relu << 12) | ((R & 15) << 19), ((zin & 255) << 8) | ((zout & 255) << 16),
                         0, 0, 0, 0, 1 | w6, 0])
        t = dict(layer=f"{'c' if G else 'd'}{k}", n_in=int(n_in), n_out=int(n_store), R=R, C=C, code=code, words=L["words"], tile_base=base,
                 entry=entry, zin=zin, zout=zout, relu=bool(relu), shift=sorted(set((-s).tolist())), src_bank=src, dst_bank=dst, cycles=L["cycles"])
        if G:
            t["gconv"] = {k2: G[k2] for k2 in ("H", "W", "Ho", "Wo", "kh", "kw", "sy", "sx", "ci", "co", "mode", "taps", "nt", "SX", "SY", "FY")}
        table.append(t)
        base += R * C
        entry += TILE_COLS * C
    os.makedirs(outdir, exist_ok=True)
    hexw = lambda a: "\n".join("%08x" % v for v in np.frombuffer(np.ascontiguousarray(a).astype(np.int8).tobytes(), "<u4")) + "\n"
    open(os.path.join(outdir, "tiles.hex"), "w").write(hexw(tiles))
    open(os.path.join(outdir, "params.hex"), "w").write("\n".join("%08x" % (int(v) & 0xFFFFFFFF) for v in prm.reshape(-1)) + "\n")
    open(os.path.join(outdir, "desc.hex"), "w").write("\n".join("%08x" % v for d in desc for v in d) + "\n")
    net = [len(ops), ntiles, nent, n_first] + [v for t in table for v in (t["n_out"], t["cycles"])]
    open(os.path.join(outdir, "net.hex"), "w").write("\n".join("%08x" % v for v in net) + "\n")
    prog = dict(model=os.path.basename(model_path) if model_path else None,
                model_sha256=hashlib.sha256(open(model_path, "rb").read()).hexdigest() if model_path else None, rule=rule,
                tiles=ntiles, parameter_entries=nent, records=len(desc), total_cycles=int(sum(t["cycles"] for t in table)),
                passes=int(sum(L["passes"] for L in layers)), layers=table,
                files={f: hashlib.sha256(open(os.path.join(outdir, f), "rb").read()).hexdigest() for f in ("tiles.hex", "params.hex", "desc.hex", "net.hex")})
    if gc:
        prog["build"] = "cim_gseq with DENSE and GCONV (general convolution mode, docs/NET5_DESIGN.md)"
    json.dump(prog, open(os.path.join(outdir, "prog.json"), "w"), indent=1)
    return prog


# RTL cycle counts [M], per operation: docs/NET2_RESULTS.md (N2) and docs/AD_RESULTS.md
RTL_RESNET8 = [9262, 27684, 27684, 8206, 13860, 23076, 4638, 4110, 11556, 20772, 2336, 2062, 526, 42]
RTL_AD = [765, 180, 180, 180, 54, 101, 180, 180, 180, 756]
MLPERF = os.path.join(HERE, "..", "..", "mlperf_tiny", "tiny", "benchmark", "training")
SELF_CHECK_MODELS = dict(
    dscnn=os.path.join(HERE, "..", "..", "kws_gate", "mlperf_tiny_kws", "trained_models", "kws_ref_model.tflite"),
    resnet8=os.path.join(MLPERF, "image_classification", "trained_models", "pretrainedResnet_quant.tflite"),
    ad=os.path.join(MLPERF, "anomaly_detection", "trained_models", "ad01_int8.tflite"),
    dnn_s=os.path.expanduser("~/APlus_Project/ml_zoo_kws/cnn_dnn_fec0bb5/dnn_s_quantized.tflite"))


def self_check():
    """Each network's cycles as computed by this file from the model alone, against the prediction frozen before its RTL and the RTL."""
    import hashlib
    import resnet_sched as rs
    from ad_sched import dense
    from resnet_int import PARAMS
    out = []
    # the word counts the frozen scripts wrote by hand
    P = np.load(PARAMS)
    for n, (_, _, cin, k) in rs.CONV.items():
        assert gseq_words(k * k * cin, cin) == rs.conv_cycles(n, P)[2], n
    for n_in in range(1, 1025):
        assert gseq_words(n_in, n_in) == [-(-min(TILE_ROWS, n_in - TILE_ROWS * r) // GSEQ_WORD_CH) for r in range(dense(n_in, 16)["R"])], n_in
    out.append("word counts: = resnet_sched.py on its 9 convolutions, = ad_sched.py for every dense layer of 1 to 1,024 inputs")
    # keyword spotting on cim_seq: unchanged
    s = summarise(map_and_predict(parse(SELF_CHECK_MODELS["dscnn"])), "dscnn")
    d4 = json.load(open(os.path.join(HERE, "dwu_prediction.json")))["D4"]
    assert s["cycles"] == d4["cycles"] == 67789 and s["tiles_network"] == 21, s["cycles"]
    assert all(s["counts"][k] == d4[k2] for k, k2 in (("passes", "engine_passes"), ("act_reads", "act_reads"),
                                                       ("act_byte_writes", "act_byte_writes"), ("requant", "requant"), ("macs", "dwu_macs")))
    out.append(f"MLPerf Tiny DS-CNN, cim_seq: {s['cycles']} cycles and its counters = model/dwu_prediction.json (frozen 95b8cf8) = RTL 67,789")
    # ResNet8 on cim_gseq
    g = parse(SELF_CHECK_MODELS["resnet8"])
    frozen = json.load(open(os.path.join(HERE, "resnet_prediction.json")))
    for rule in GSEQ_RULES:
        L = map_gseq(g, rule)
        c = [x["cycles"] for x in L]
        if rule == "b610c36":
            assert c == [o["cycles"] for o in frozen["ops"]] and sum(c) == frozen["total"] == 155811, c
            assert sum(x["tiles"] for x in L) == 86 and sum(x["passes"] for x in L) == 15617
            out.append(f"ResNet8, cim_gseq, rule b610c36: {sum(c)} cycles, all 14 operations = model/resnet_prediction.json (frozen before "
                       f"the RTL); RTL {sum(RTL_RESNET8)} (+{sum(RTL_RESNET8) - sum(c)}); tiles 86, passes 15,617 = RTL")
        elif rule == "proved":
            assert c == RTL_RESNET8 and sum(c) == 155814, c
            out.append(f"ResNet8, cim_gseq, rule proved: {sum(c)} cycles, all 14 operations = RTL (docs/FORMAL_NET2_RESULTS.md)")
        else:
            conv = [i for i, x in enumerate(L) if x["op"] == "CONV_2D"]
            assert all(c[i] == RTL_RESNET8[i] for i in conv)
            out.append(f"ResNet8, cim_gseq, rule {rule}: its 9 convolutions = RTL (where the two residuals were measured: calibration, "
                       f"not a test); FC in dense mode {c[-1]} (ResNet8's program uses the FC operation, RTL 42)")
    # anomaly detection on cim_gseq
    path = SELF_CHECK_MODELS["ad"]
    ad = json.load(open(os.path.join(HERE, "ad_prediction.json")))
    assert hashlib.sha256(open(path, "rb").read()).hexdigest() == ad["model_sha256"]
    g = parse(path)
    for rule in ("cfd1a4b", "net4", "net5", "proved"):
        L = map_gseq(g, rule)
        c = [x["cycles"] for x in L]
        assert c == [r["cycles"] for r in ad["layers"]] and [x["rule_cycles"] for x in L] == [r["rule"] for r in ad["layers"]] and sum(c) == 2756, c
        assert [x["tiles"] for x in L] == [r["tiles"] for r in ad["layers"]] and sum(x["tiles"] for x in L) == 266
        assert c == RTL_AD
        out.append(f"Anomaly detection, cim_gseq, rule {rule}: {sum(c)} cycles, all 10 layers = model/ad_prediction.json (frozen before the RTL) "
                   f"= RTL; tiles 266")
    # the dense words of rule net4 against the RTL's gather (rtl/cim_gseq.sv): one code per layer
    for n_in in range(1, 1025):
        assert dense_words_rtl(n_in) == [8] * (-(-n_in // 64)) if n_in > 32 else dense_words_rtl(n_in) == [1 if n_in <= 8 else 2 if n_in <= 16 else 4]
    # the program the flow writes, against the one model/gen_ad_vectors.py wrote for the anomaly detection RTL (tb/ad_vec, not committed)
    ref = os.path.join(HERE, "..", "tb", "ad_vec")
    if all(os.path.exists(os.path.join(ref, f)) for f in ("tiles.hex", "params.hex", "desc.hex")):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            emit_dense(g, map_gseq(g, "net4"), td, path, "net4")
            same = [open(os.path.join(td, f)).read() == open(os.path.join(ref, f)).read() for f in ("tiles.hex", "params.hex", "desc.hex")]
        assert all(same), same
        out.append("Anomaly detection: the program written by the flow (tiles, parameters, records) = byte for byte the one of gen_ad_vectors.py "
                   "that passed AD1 to AD6")
    else:
        out.append("Anomaly detection: tb/ad_vec missing, the written program was NOT compared (run model/gen_ad_vectors.py)")
    # rule net5 (docs/NET5_GATES.md): the same as net4 on every operation of ResNet8 and DNN-S; DNN-S's frozen program byte for byte
    g = parse(SELF_CHECK_MODELS["resnet8"])
    assert all((a["cycles"], a["tiles"], a.get("words")) == (b["cycles"], b["tiles"], b.get("words"))
               for a, b in zip(map_gseq(g, "net4"), map_gseq(g, "net5")))
    out.append("ResNet8 and anomaly detection, rule net5: every operation = net4 (no convolution of ResNet8 needs the general mode)")
    dnn = SELF_CHECK_MODELS["dnn_s"]
    if os.path.exists(dnn):
        import tempfile
        g = parse(dnn)
        frozen = json.load(open(os.path.join(HERE, "net4_prediction.json")))
        assert hashlib.sha256(open(dnn, "rb").read()).hexdigest() == frozen["model_sha256"]
        with tempfile.TemporaryDirectory() as td:
            prog = emit_dense(g, map_gseq(g, "net5"), td, dnn, "net5")
        assert prog["files"] == frozen["files"] and prog["total_cycles"] == 990, prog["files"]
        out.append("ARM DNN-S, rule net5: the program written = the one frozen in model/net4_prediction.json (SHA-256 of all four files), "
                   "990 cycles = RTL = board")
    else:
        out.append("ARM DNN-S: model file missing, rule net5 NOT compared with its frozen program")
    return out


# ---------------------------------------------------------------- inputs
def make_inputs(g, n_random, real, real_n, seed=1):
    shape = g["input"]["shape"]
    rng = np.random.default_rng(seed)
    xs = [np.full(shape, -128), np.full(shape, 127)]
    xs += [rng.integers(-128, 128, size=shape) for _ in range(n_random)]
    src = "random and extremes"
    if real == "kws" and int(np.prod(shape)) == 490:
        import glob
        sys.path.insert(0, os.path.join(HERE, "..", "..", "kws_gate"))
        import gate2_eval as gv
        import mfcc_int as mi
        files = []
        for lab in gv.LABELS:
            files += sorted(glob.glob(os.path.join(gv.TEST, lab, "*.wav")))
        step = max(len(files) // real_n, 1)
        xs += [mi.cim_mfcc_int(gv.read_wav(p)).reshape(shape) for p in files[::step][:real_n]]
        src += f", {min(real_n, len(files[::step]))} GSC test clips through HopCIM's integer MFCC (MLPerf's front-end)"
    elif real == "cifar" and list(shape[-3:]) == [32, 32, 3]:
        from resnet_int import cifar
        x, _ = cifar(real_n)
        xs += [xi.reshape(shape) for xi in x]
        src += f", {real_n} CIFAR-10 test images"
    return xs, src


# ---------------------------------------------------------------- report
def report(path, name, n_random, real, real_n, dw_on_unit=True, seq="cim_seq", rule=GSEQ_RULE_LATEST, emit=None):
    g = parse(path)
    xs, src = make_inputs(g, n_random, real, real_n)
    per_op, cls = check(path, g, xs)
    b = bounds(g)
    if seq == "cim_gseq":
        layers = map_gseq(g, rule)
        s = summarise_gseq(layers, name, rule)
        if emit:
            s["program"] = emit_dense(g, layers, emit, path, rule)
    else:
        layers = map_and_predict(g, dw_on_unit)
        s = summarise(layers, name)
    res = dict(model=os.path.abspath(path), name=name, ops=[o["op"] for o in g["ops"]],
               exact=dict(inputs=len(xs), source=src, per_op=per_op, all_exact=all(r["wrong"] == 0 for r in per_op), class_diff=cls),
               bounds=b, layers=layers, summary=s)
    os.makedirs(OUT_DIR, exist_ok=True)
    json.dump(res, open(os.path.join(OUT_DIR, f"{name}.json"), "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
    md = [f"# {name}: HopCIM flow report", "", f"Model `{os.path.basename(path)}`; operators {', '.join(sorted(set(res['ops'])))}.", "",
          f"**Exact:** {len(xs)} inputs ({src}): every operator's output equal to TFLite's reference kernels: "
          f"**{'yes' if res['exact']['all_exact'] else 'NO'}** (class differs on {cls}).", "",
          "| Layer | Out | acc bits (int32 / engine 48) | DWU products (20-bit) | multiplier range | shifts | activation |", "|---|---|---|---|---|---|---|"]
    for r in b:
        md.append(f"| {r['op']} | {r['out']} | {r['acc_bits']} ({'ok' if r['int32_ok'] else 'OVER'} / {'ok' if r['engine48_ok'] else 'OVER'}) | "
                  f"{(str(r['dwu_products_bits']) + (' ok' if r['dwu20_ok'] else ' OVER')) if 'dwu_products_bits' in r else '–'} | "
                  f"{r['q_min']}..{r['q_max']} | {r['shift_min']}..{r['shift_max']} | {r['act']} |")
    md += ["", "| Layer | Engine | Tiles | Passes | Cycles [prediction] | Rule |", "|---|---|---:|---:|---:|---|"]
    for L in layers:
        md.append(f"| {L['op']} {L['out_shape']} | {L['engine']} | {L['tiles']} | {L['passes']} | {L['cycles']} | {L.get('rule', '')} |")
    if seq == "cim_gseq":
        md += ["", f"Sequencer `cim_gseq`, rule `{rule}`. Tiles: **{s['tiles_network']}** (largest layer {s['max_layer_tiles']}); "
               f"fits the {GSEQ_TILES}-tile board build: {s['fits']['tiles']}; operators supported: {s['fits']['ops']}.",
               f"Network cycles [prediction], go to done: **{s['cycles']}**; passes {s['passes']}.", f"Energy: {s['energy_note']}."]
        open(os.path.join(OUT_DIR, f"{name}.md"), "w").write("\n".join(md) + "\n")
        return res
    md += ["", f"Tiles: network {s['tiles_network']} + front-end {FE_TILES} = **{s['tiles_total']}** ({s['macros']} macros of {TILES_PER_MACRO}); "
           f"largest layer {s['max_layer_tiles']}; activation tensor up to {s['act_words_peak_tensor']} words (two buffers of 1,250 today).",
           f"Fits today's hardware: tiles {s['fits']['tiles']}, activation memory {s['fits']['act']}, depthwise unit's 3x3 stride-1 layers {s['fits']['dwu']}, operators {s['fits']['ops']}.",
           f"Network cycles [prediction]: **{s['cycles']}**; worst hop {s['worst_hop']}; lowest real-time clock {s['fmin_mhz']} MHz.",
           f"Energy per inference [E]: **{s['energy_nj']:.1f} nJ**" if s["energy_nj"] else "Energy: not predicted (unsupported operator)",
           ("; power [E] at 20 ms / 40 ms / U: " + " / ".join(f"{s['power_uw'][k]:.2f}" for k in (1, 2, 16)) + " uW") if s["power_uw"] else ""]
    open(os.path.join(OUT_DIR, f"{name}.md"), "w").write("\n".join(md) + "\n")
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("model", nargs="?")
    ap.add_argument("--name")
    ap.add_argument("--random", type=int, default=50)
    ap.add_argument("--real", default="none", choices=["kws", "cifar", "none"])
    ap.add_argument("--real-n", type=int, default=100)
    ap.add_argument("--dw-on-cim", action="store_true", help="map depthwise layers on block-diagonal tiles (S) instead of the unit")
    ap.add_argument("--seq", default="cim_seq", choices=["cim_seq", "cim_gseq"], help="target sequencer (default cim_seq)")
    ap.add_argument("--gseq-rule", default=GSEQ_RULE_LATEST, choices=list(GSEQ_RULES), help="cim_gseq rule as frozen with a gate (default: the latest)")
    ap.add_argument("--emit", metavar="DIR", help="cim_gseq, fully connected networks: write the hardware program (tiles, parameters, records) to DIR")
    ap.add_argument("--self-check", action="store_true", help="reproduce the three frozen predictions from the model files, then stop")
    a = ap.parse_args()
    if a.self_check:
        for line in self_check():
            print(line)
        print("self-check: PASS")
        sys.exit(0)
    if not a.model:
        ap.error("a model file is needed (or --self-check)")
    name = a.name or os.path.splitext(os.path.basename(a.model))[0] + ("_gseq" if a.seq == "cim_gseq" else "")
    r = report(a.model, name, a.random, a.real, a.real_n, not a.dw_on_cim, a.seq, a.gseq_rule, a.emit)
    s = r["summary"]
    print(f"{name}: exact {r['exact']['all_exact']} on {r['exact']['inputs']} inputs; tiles {s['tiles_total']}; cycles {s['cycles']}; "
          f"energy {s['energy_nj']} nJ; fits {s['fits']}")

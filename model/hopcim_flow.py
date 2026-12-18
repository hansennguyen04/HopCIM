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
        b = np.abs(bt["data"]) if bt is not None and "data" in bt else 0
        prod = xmax * wsum
        tot = prod + b
        bits = int(math.ceil(math.log2(float(tot.max()) + 1))) + 1
        y = op["outputs"][0]
        q, s = requant_params(xi, wt, y, len(np.atleast_1d(wsum)))
        r = dict(op=op["op"], out=y["shape"], x_minus_zp_bits=int(math.ceil(math.log2(xmax + 1))) + 1, acc_max=int(tot.max()), acc_bits=bits,
                 int32_ok=bits <= 32, engine48_ok=bits <= ENGINE_ACC_BITS, q_min=int(q.min()), q_max=int(q.max()),
                 shift_min=int(s.min()), shift_max=int(s.max()), act=op["opt"].get("act"))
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
GSEQ_RULES = {"b610c36": dict(per_layer=0, first=0, fc="allowance"),
              "cfd1a4b": dict(per_layer=1, first=9, fc="dense"),
              "net4": dict(per_layer=1, first=9, fc="dense", dense_words="rtl")}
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


def map_gseq(g, rule=GSEQ_RULE_LATEST):
    import resnet_sched as rs                                # frozen at b610c36: constants
    from ad_sched import gseq_cycles                         # frozen at cfd1a4b: the pass loop of resnet_sched.conv_cycles, words as input
    R_ = GSEQ_RULES[rule]
    layers = []
    for op in g["ops"]:
        name = op["op"]
        if name in ("RESHAPE", "SOFTMAX"):
            continue
        x, y = op["inputs"][0], op["outputs"][0]
        H, W, C = x["shape"][-3:] if len(x["shape"]) == 4 else [1, 1, x["shape"][-1]]
        Ho, Wo, Co = y["shape"][-3:] if len(y["shape"]) == 4 else [1, 1, y["shape"][-1]]
        L = dict(op=name, in_shape=x["shape"], out_shape=y["shape"], tiles=0, passes=0)
        first = R_["first"] if not layers else 0
        if name == "CONV_2D" or (name == "FULLY_CONNECTED" and R_["fc"] == "dense"):
            w = op["inputs"][1]["shape"]                     # conv [Co, kh, kw, Cin]; FC [Co, Cin]
            rows, cin = int(np.prod(w[1:])), w[-1]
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
            L.update(engine="adder", elements=n, cycles=-(-n // rs.ADD_LANES) + rs.ADD_LAT + rs.BAR + first, rule="elements / 2 + 12 + 4")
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
    """The hardware program of a network of fully connected layers for cim_gseq's dense mode, as the CPU or a bench writes it: weight tiles
    (tiles.hex), parameter entries (params.hex: bias, multiplier, right shift), layer records (desc.hex), and a layer table for a generic bench
    (net.hex) and for people (prog.json). The layout is model/gen_ad_vectors.py's (self_check compares them). Every limit of the RTL is checked
    (rtl/cim_gseq.sv); a network outside them is refused, not approximated."""
    import hashlib
    ops = [o for o in g["ops"] if o["op"] not in ("RESHAPE", "SOFTMAX")]
    if not all(o["op"] == "FULLY_CONNECTED" for o in ops) or len(ops) != len(layers):
        raise ValueError("emit: only networks of fully connected layers (cim_gseq dense mode)")
    if len(ops) > 15:
        raise ValueError("emit: at most 15 layers in one run (nops is 4 bits)")
    ntiles, nent = sum(L["tiles"] for L in layers), sum(TILE_COLS * L["C"] for L in layers)
    tiles = np.zeros((ntiles, TILE_ROWS, TILE_COLS), np.int8)
    prm = np.zeros((nent, 3), np.int64)
    desc, table, base, entry = [], [], 0, 0
    n_first = ops[0]["inputs"][1]["data"].shape[1]
    for k, (op, L) in enumerate(zip(ops, layers)):
        x, wt, bt = op["inputs"][:3]
        y = op["outputs"][0]
        w = wt["data"]
        n_out, n_in = w.shape
        b = bt["data"] if bt is not None and "data" in bt else np.zeros(n_out, np.int64)
        q, s = requant_params(x, wt, y, n_out)
        act = op["opt"].get("act") or "NONE"
        R, C = L["R"], L["C"]
        lim = {"row tiles <= 15": R <= 15, "column tiles <= 63": C <= 63, "tile base < 512": base + R * C <= 512,
               "parameter entries <= 2048": entry + TILE_COLS * C <= 2048, "activation NONE or RELU": act in ("NONE", "RELU"),
               "right shift 0..15": bool(((s <= 0) & (s >= -15)).all()), "bias in 24 bits": bool((np.abs(b) < 1 << 23).all()),
               "multiplier in 31 bits": bool(((q >= 0) & (q < 1 << 31)).all()), "vector in one ACT bank": max(n_in, n_out) <= 2048 * GSEQ_WORD_CH}
        bad = [k2 for k2, v in lim.items() if not v]
        if bad:
            raise ValueError(f"emit: layer d{k} outside the RTL's limits: {bad}")
        full = np.zeros((TILE_ROWS * R, TILE_COLS * C), np.int8)
        full[:n_in, :n_out] = w.T
        for r in range(R):
            for c in range(C):
                tiles[base + r * C + c] = full[TILE_ROWS * r:TILE_ROWS * (r + 1), TILE_COLS * c:TILE_COLS * (c + 1)]
        prm[entry:entry + n_out] = np.stack([b, q, -s], 1)
        code, relu, src, dst = dense_code(n_in), int(act == "RELU"), k % 2, 1 - k % 2   # two ACT banks in turn; the input is in bank 0
        zin, zout = int(x["zp"][0]), int(y["zp"][0])
        desc.append([(code << 4) | (src << 8) | (dst << 10) | (relu << 12) | (R << 19), ((zin & 255) << 8) | ((zout & 255) << 16), 0, 0, 0, 0,
                     1 | (C << 1) | (base << 7) | ((entry // 16) << 16), 0])
        table.append(dict(layer=f"d{k}", n_in=int(n_in), n_out=int(n_out), R=R, C=C, code=code, words=L["words"], tile_base=base, entry=entry,
                          zin=zin, zout=zout, relu=bool(relu), shift=sorted(set((-s).tolist())), src_bank=src, dst_bank=dst, cycles=L["cycles"]))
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
    json.dump(prog, open(os.path.join(outdir, "prog.json"), "w"), indent=1)
    return prog


# RTL cycle counts [M], per operation: docs/NET2_RESULTS.md (N2) and docs/AD_RESULTS.md
RTL_RESNET8 = [9262, 27684, 27684, 8206, 13860, 23076, 4638, 4110, 11556, 20772, 2336, 2062, 526, 42]
RTL_AD = [765, 180, 180, 180, 54, 101, 180, 180, 180, 756]
MLPERF = os.path.join(HERE, "..", "..", "mlperf_tiny", "tiny", "benchmark", "training")
SELF_CHECK_MODELS = dict(
    dscnn=os.path.join(HERE, "..", "..", "kws_gate", "mlperf_tiny_kws", "trained_models", "kws_ref_model.tflite"),
    resnet8=os.path.join(MLPERF, "image_classification", "trained_models", "pretrainedResnet_quant.tflite"),
    ad=os.path.join(MLPERF, "anomaly_detection", "trained_models", "ad01_int8.tflite"))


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
    for rule in ("cfd1a4b", "net4"):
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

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
ResNet8 on cim_gseq) are validated against RTL; every other prediction is labelled a prediction.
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
def report(path, name, n_random, real, real_n, dw_on_unit=True):
    g = parse(path)
    xs, src = make_inputs(g, n_random, real, real_n)
    per_op, cls = check(path, g, xs)
    b = bounds(g)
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
    ap.add_argument("model")
    ap.add_argument("--name")
    ap.add_argument("--random", type=int, default=50)
    ap.add_argument("--real", default="none", choices=["kws", "cifar", "none"])
    ap.add_argument("--real-n", type=int, default=100)
    ap.add_argument("--dw-on-cim", action="store_true", help="map depthwise layers on block-diagonal tiles (S) instead of the unit")
    a = ap.parse_args()
    name = a.name or os.path.splitext(os.path.basename(a.model))[0]
    r = report(a.model, name, a.random, a.real, a.real_n, not a.dw_on_cim)
    s = r["summary"]
    print(f"{name}: exact {r['exact']['all_exact']} on {r['exact']['inputs']} inputs; tiles {s['tiles_total']}; cycles {s['cycles']}; "
          f"energy {s['energy_nj']} nJ; fits {s['fits']}")

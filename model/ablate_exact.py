#!/usr/bin/env python3
"""Part B of docs/ABLATION_GATES.md (frozen at 837b835): arithmetic shortcuts against TensorFlow Lite's outputs and decisions.

usage (run from anywhere, with ~/venvs/kwsgate/bin/python):
  ablate_exact.py inputs        build the real inputs once, into CACHE (outside the repository: ToyCar-derived data is CC BY-NC-SA)
  ablate_exact.py v3            gate V3: every shortcut changes a value on 1,000 random inputs of some model; identity = hopcim_flow.forward
  ablate_exact.py v1            gate V1: the exact model (this file's batched form) = TFLite on every real input
  ablate_exact.py score         Part B on the real inputs: m1 to m4 for every shortcut and model, JSON and the table
  ablate_exact.py erratum       the erratum of docs/ABLATION_RESULTS.md: V1, then the scoring, for ARM's three DS-CNNs with the same MFCC values
                                at each model's own input scale (the frozen inputs are quantised at MLPerf's scale)
The exact model is hopcim_flow's arithmetic, batched over inputs; with the identity shortcut it must equal hopcim_flow.forward (V3).
"""
import hashlib
import json
import math
import os
import sys
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hopcim_flow as hf                                    # noqa: E402
from dscnn_int import quantize_multiplier, rdbp, srdhm     # noqa: E402

ROOT = os.path.expanduser("~/APlus_Project")
CACHE = os.path.join(ROOT, "ablation_cache")                # never committed
ZOO = ROOT + "/ml_zoo_kws/"
MODELS = {  # name: (model file, inputs, label order, accuracy reported)
    "mlperf_dscnn": (hf.SELF_CHECK_MODELS["dscnn"], "kws", "mlperf", True),
    "ds_cnn_s": (ZOO + "ds_cnn_s/ds_cnn_s_quantized.tflite", "kws", "arm", True),
    "ds_cnn_m": (ZOO + "ds_cnn_m/ds_cnn_m_quantized.tflite", "kws", "arm", True),
    "ds_cnn_l": (ZOO + "ds_cnn_l/ds_cnn_l_quantized.tflite", "kws", "arm", True),
    "resnet8": (hf.SELF_CHECK_MODELS["resnet8"], "cifar", None, True),
    "ad": (hf.SELF_CHECK_MODELS["ad"], "toycar", None, True),
    "dnn_s": (ZOO + "cnn_dnn_fec0bb5/dnn_s_quantized.tflite", "net4", None, False),
    "cnn_s": (ZOO + "cnn_dnn_fec0bb5/cnn_s_quantized.tflite", "net5", None, False),
}
MLPERF_WORDS = ["down", "go", "left", "no", "off", "on", "right", "stop", "up", "yes", "_silence_", "_unknown_"]
ARM_WORDS = ["_silence_", "_unknown_", "yes", "no", "up", "down", "left", "right", "on", "off", "stop", "go"]
BATCH = 256

# ---------------------------------------------------------------- the shortcuts (gate section 2), fixed
SHORTCUTS = {
    "S1": dict(req="f32"), "S2": dict(req="onestep"), "S3": dict(req="nosecond"), "S4": dict(req="trunc"), "S5": dict(req="q16"),
    "S6": dict(wrap=1), "S6b": dict(wrap=2), "S7": dict(pool="floor"), "S8": dict(add="float"),
}
for frac in (0.1, 0.3, 1.0):
    for seed in (1, 2, 3):
        SHORTCUTS[f"S9_{frac:g}_seed{seed}"] = dict(noise=frac / 100.0, seed=seed)


def applies(sc_name, g):
    ops = {op["op"] for op in g["ops"]}
    if sc_name == "S7":
        return "AVERAGE_POOL_2D" in ops
    if sc_name == "S8":
        return "ADD" in ops
    return True


# ---------------------------------------------------------------- arithmetic
def half_away(v):
    return (np.sign(v) * np.floor(np.abs(v) + 0.5)).astype(np.int64)


def wrap(acc, bits):
    m = np.int64(1) << (bits - 1)
    return ((acc + m) & ((m << 1) - 1)) - m


def scales(xi, wt, y, n):
    s_in, s_out = float(xi["scale"][0]), float(y["scale"][0])
    sw = np.asarray(wt["scale"], np.float64) if len(wt["scale"]) > 1 else np.full(n, float(wt["scale"][0]))
    return s_in, sw, s_out


def requant(acc, xi, wt, y, n, sc):
    kind = sc.get("req", "exact")
    if kind == "exact":
        q, s = hf.requant_params(xi, wt, y, n)
        return hf.mbqm(acc, q, s)
    s_in, sw, s_out = scales(xi, wt, y, n)
    if kind == "onestep":                                   # S2: round-half-away(acc x real scale), float64
        return half_away(acc * (s_in * sw / s_out))
    if kind == "f32":                                       # S1: effective scale in float32, then quantised as usual
        m = (np.float32(s_in) * sw.astype(np.float32)) / np.float32(s_out)
        qs = [quantize_multiplier(float(np.float32(v))) for v in m]
        q, s = np.array([a for a, _ in qs], np.int64), np.array([b for _, b in qs], np.int64)
        return hf.mbqm(acc, q, s)
    q, s = hf.requant_params(xi, wt, y, n)
    if kind == "q16":                                       # S5: multiplier rounded to 16 significant bits, renormalised
        q2 = ((q + (1 << 14)) >> 15) << 15
        over = q2 >= (1 << 31)
        q, s = np.where(over, q2 >> 1, q2), np.where(over, s + 1, s)
        return hf.mbqm(acc, q, s)
    left, right = np.maximum(s, 0), np.maximum(-s, 0)
    a = acc * (np.int64(1) << left)
    if kind == "nosecond":                                  # S3: fixed-point multiply kept, final shift by floor
        return srdhm(a, q) >> right
    if kind == "trunc":                                     # S4: both steps floor
        assert np.abs(a).max() < (1 << 31)
        return ((a * q) >> 31) >> right
    raise ValueError(kind)


class Run:
    """One forward pass of a batch, with one shortcut; counts wrapped accumulators."""

    def __init__(self, g, sc, B, batch_id):
        self.g, self.sc, self.B, self.batch_id, self.wraps = g, sc, B, batch_id, 0

    def acc_hook(self, acc, k):
        sc = self.sc
        if sc.get("wrap"):
            b = self.B[k]["acc_reach_bits"] - sc["wrap"]
            w = wrap(acc, b)
            self.wraps += int((w != acc).sum())
            acc = w
        if sc.get("noise"):
            amax = max(abs(self.B[k]["acc_reach"][0]), abs(self.B[k]["acc_reach"][1]))
            rng = np.random.default_rng([sc["seed"], k, self.batch_id])
            acc = acc + np.rint(rng.normal(0.0, sc["noise"] * amax, acc.shape)).astype(np.int64)
        return acc

    def conv(self, x, op, depthwise, k):                    # x: (N, H, W, C), hopcim_flow.conv_like batched
        xi, wt, bt = op["inputs"][:3]
        y = op["outputs"][0]
        o = op["opt"]
        w = wt["data"].astype(np.int64)
        if depthwise:
            _, kh, kw, c = w.shape
        else:
            co, kh, kw, ci = w.shape
        N, H, W, C = x.shape
        sh, sw = o["strideH"], o["strideW"]
        Ho, ph = hf.out_pad(H, kh, sh, o["padding"])
        Wo, pw = hf.out_pad(W, kw, sw, o["padding"])
        xp = np.zeros((N, H + kh + sh * Ho, W + kw + sw * Wo, C), np.int64)
        xp[:, ph:ph + H, pw:pw + W] = x - int(xi["zp"][0])
        cout = c if depthwise else co
        acc = np.zeros((N, Ho, Wo, cout), np.int64)
        for fy in range(kh):
            for fx in range(kw):
                patch = xp[:, fy: fy + sh * Ho: sh, fx: fx + sw * Wo: sw]
                acc += patch * w[0, fy, fx] if depthwise else patch @ w[:, fy, fx, :].T
        acc += bt["data"].astype(np.int64)
        acc = self.acc_hook(acc, k)
        lo, hi = hf.act_range(o.get("act"), y)
        return np.clip(requant(acc, xi, wt, y, cout, self.sc) + int(y["zp"][0]), lo, hi)

    def fc(self, x, op, k):
        xi, wt, bt = op["inputs"][:3]
        y = op["outputs"][0]
        w = wt["data"].astype(np.int64)
        acc = (x.reshape(x.shape[0], -1) - int(xi["zp"][0])) @ w.T
        if bt is not None and "data" in bt:
            acc = acc + bt["data"].astype(np.int64)
        acc = self.acc_hook(acc, k)
        lo, hi = hf.act_range(op["opt"].get("act"), y)
        return np.clip(requant(acc, xi, wt, y, w.shape[0], self.sc) + int(y["zp"][0]), lo, hi)

    def pool(self, x, op):
        o = op["opt"]
        kh, kw, sh, sw = o["filterHeight"], o["filterWidth"], o["strideH"], o["strideW"]
        N, H, W, C = x.shape
        Ho, ph = hf.out_pad(H, kh, sh, o["padding"])
        Wo, pw = hf.out_pad(W, kw, sw, o["padding"])
        out = np.zeros((N, Ho, Wo, C), np.int64)
        for i in range(Ho):
            for j in range(Wo):
                y0, x0 = i * sh - ph, j * sw - pw
                win = x[:, max(y0, 0):min(y0 + kh, H), max(x0, 0):min(x0 + kw, W)].reshape(N, -1, C)
                acc, n = win.sum(1), win.shape[1]
                if self.sc.get("pool") == "floor":         # S7
                    out[:, i, j] = acc // n
                else:
                    out[:, i, j] = np.where(acc > 0, (acc + n // 2) // n, -((-(acc - n // 2)) // n))
        lo, hi = hf.act_range(o.get("act"), op["outputs"][0])
        return np.clip(out, lo, hi)

    def add(self, a, b, op):
        if self.sc.get("add") != "float":
            return hf.add(a, b, op)
        x1, x2 = op["inputs"][:2]
        y = op["outputs"][0]
        s1, s2, so = float(x1["scale"][0]), float(x2["scale"][0]), float(y["scale"][0])
        v = half_away((s1 * (a - int(x1["zp"][0])) + s2 * (b - int(x2["zp"][0]))) / so) + int(y["zp"][0])
        lo, hi = hf.act_range(op["opt"].get("act"), y)
        return np.clip(v, lo, hi)

    def forward(self, X):
        """X: (N, ...) int; returns {tensor index: (N, ...) int64}, stopping before SOFTMAX."""
        g = self.g
        N = X.shape[0]
        v = {g["input"]["index"]: np.asarray(X, np.int64).reshape((N,) + tuple(g["input"]["shape"][1:]))}
        k = 0
        for op in g["ops"]:
            name = op["op"]
            t_out = op["outputs"][0]
            ins = [v.get(t["index"]) for t in op["inputs"]]
            if name in ("CONV_2D", "DEPTHWISE_CONV_2D"):
                r = self.conv(ins[0].reshape((N,) + tuple(ins[0].shape[-3:])), op, name == "DEPTHWISE_CONV_2D", k)
                k += 1
            elif name == "FULLY_CONNECTED":
                r = self.fc(ins[0], op, k)
                k += 1
            elif name == "AVERAGE_POOL_2D":
                r = self.pool(ins[0].reshape((N,) + tuple(ins[0].shape[-3:])), op)
            elif name == "ADD":
                r = self.add(ins[0].reshape((N,) + tuple(t_out["shape"][1:])), ins[1].reshape((N,) + tuple(t_out["shape"][1:])), op)
            elif name == "RESHAPE":
                r = ins[0]
            elif name == "SOFTMAX":
                break
            else:
                raise NotImplementedError(name)
            v[t_out["index"]] = np.asarray(r, np.int64).reshape((N,) + tuple(t_out["shape"][1:]))
        return v


def last_index(g):
    return [op for op in g["ops"] if op["op"] not in ("RESHAPE", "SOFTMAX")][-1]["outputs"][0]["index"]


def logits(g, X, sc, B):
    """Final int8 values before softmax for all inputs, in batches; and the wrap count."""
    out, wraps, t = [], 0, last_index(g)
    for i in range(0, len(X), BATCH):
        r = Run(g, sc, B, i // BATCH)
        out.append(r.forward(X[i:i + BATCH])[t].reshape(len(X[i:i + BATCH]), -1))
        wraps += r.wraps
    return np.concatenate(out), wraps


# ---------------------------------------------------------------- real inputs
def kws_one(p):
    sys.path.insert(0, ROOT + "/kws_gate")
    import gate2_eval as gv
    import mfcc_int as mi
    return mi.cim_mfcc_int(gv.read_wav(p)).reshape(-1)


def build_inputs():
    import glob
    os.makedirs(CACHE, exist_ok=True)
    sys.path.insert(0, ROOT + "/kws_gate")
    import gate2_eval as gv
    files = []
    for lab in gv.LABELS:
        files += [(p, lab) for p in sorted(glob.glob(os.path.join(gv.TEST, lab, "*.wav")))]
    assert len(files) == 4890, len(files)
    with Pool(4) as pool:
        X = np.stack(pool.map(kws_one, [p for p, _ in files], chunksize=40)).astype(np.int64)
    np.savez(os.path.join(CACHE, "kws.npz"), X=X, words=np.array([w for _, w in files]), files=np.array([p for p, _ in files]))
    print("kws", X.shape, int(X.min()), int(X.max()))
    from resnet_int import cifar
    x, lab = cifar(10000)
    np.savez(os.path.join(CACHE, "cifar.npz"), X=x.reshape(10000, -1).astype(np.int64), labels=lab)
    print("cifar", x.shape)
    sys.path.insert(0, ROOT + "/research_discovery/20261217_toycar")
    import csv
    import score_ad as s
    g = hf.parse(s.MODEL)
    si, zi = float(g["input"]["scale"][0]), int(g["input"]["zp"][0])
    off = [r[0].replace("_hist_librosa.bin", ".wav") for r in csv.reader(open(s.B + "evaluation/datasets/ad01/y_labels.csv"))]
    assert len(off) == 248 and all(os.path.exists(os.path.join(s.TEST, f)) for f in off), len(off)
    F = np.stack([s.features(os.path.join(s.TEST, f)) for f in off])
    q = F / np.float32(si)
    Q = np.clip(np.where(q >= 0, np.floor(q + 0.5), np.ceil(q - 0.5)) + zi, -128, 127).astype(np.int64)
    np.savez(os.path.join(CACHE, "toycar.npz"), F=F, Q=Q, anomalous=np.array([int(f.startswith("anomaly")) for f in off]), files=np.array(off))
    print("toycar", F.shape)


ERRATUM = ["ds_cnn_s", "ds_cnn_m", "ds_cnn_l"]
MLPERF_SCALE, MLPERF_ZP = 0.58470291, 83                    # the input quantisation of HopCIM's integer MFCC


def load_inputs(name, own_scale=False):
    path, src, order, _ = MODELS[name]
    if own_scale:                                           # erratum: the same MFCC values, quantised at the model's own input scale
        assert name in ERRATUM
        d = load_inputs(name)
        t = hf.parse(path)["input"]
        x = np.clip(np.rint((d["X"].astype(np.int64) - MLPERF_ZP) * MLPERF_SCALE / float(t["scale"][0])) + int(t["zp"][0]), -128, 127)
        return dict(d, X=x.astype(np.int64))
    if src == "kws":
        d = np.load(os.path.join(CACHE, "kws.npz"))
        words = list(d["words"])
        lab = np.array([(MLPERF_WORDS if order == "mlperf" else ARM_WORDS).index(w) for w in words])
        return dict(X=d["X"], labels=lab)
    if src == "cifar":
        d = np.load(os.path.join(CACHE, "cifar.npz"))
        return dict(X=d["X"], labels=d["labels"])
    if src == "toycar":
        d = np.load(os.path.join(CACHE, "toycar.npz"))
        return dict(X=d["Q"].reshape(-1, 640), F=d["F"], anomalous=d["anomalous"])
    d = np.load(os.path.join(ROOT, "hopcim", "sim", "net4_ref" if src == "net4" else "net5_ref",
                             "net4_reference.npz" if src == "net4" else "net5_reference.npz"))
    return dict(X=d["X"].astype(np.int64), labels=d["labels"])


# ---------------------------------------------------------------- statistics and decisions
def wilson(k, n, z=1.959964):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def mcnemar_p(b, c):
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def auc(y, s):
    y, s = np.asarray(y), np.asarray(s)
    p, q = s[y == 1][:, None], s[y == 0][None]
    return float(np.mean((p > q) + 0.5 * (p == q)))


def ad_scores(g, Y, F):
    so, zo = float(g["output"]["scale"][0]), int(g["output"]["zp"][0])
    rec = Y.reshape(F.shape[0], F.shape[1], -1)
    return np.mean((F - (rec.astype(np.float32) - zo) * np.float32(so)) ** 2, axis=(1, 2))


def youden(y, s):
    y = np.asarray(y)
    best, thr = -2.0, None
    for t in np.unique(s):
        j = np.mean(s[y == 1] >= t) - np.mean(s[y == 0] >= t)
        if j > best:
            best, thr = j, float(t)
    return thr


# ---------------------------------------------------------------- gates and scoring
def model_ctx(name):
    g = hf.parse(MODELS[name][0])
    return g, hf.bounds(g)


def v3_task(name):
    g, B = model_ctx(name)
    rng = np.random.default_rng(1)
    shape = g["input"]["shape"]
    X = rng.integers(-128, 128, size=(1000, int(np.prod(shape[1:])))).astype(np.int64)
    ref, _ = logits(g, X, {}, B)
    t = last_index(g)
    same = all(np.array_equal(hf.forward(g, X[i].reshape(shape))[t].ravel(), ref[i]) for i in range(0, 1000, 1 if name != "resnet8" else 10))
    changed = {}
    for sn, sc in SHORTCUTS.items():
        if applies(sn, g):
            y, _ = logits(g, X, sc, B)
            changed[sn] = int((y != ref).sum())
    return name, same, changed


def v1_task(name, own_scale=False):
    g, B = model_ctx(name)
    d = load_inputs(name, own_scale)
    X = d["X"]
    ref, _ = logits(g, X, {}, B)
    path = MODELS[name][0]
    if name == "ad":                                        # TFLite Micro
        sys.path.append(os.path.expanduser("~/venvs/mlperf_tiny/lib/python3.10/site-packages"))     # tflite_micro only (last on the path), as ad_reference.py
        from tflite_micro import runtime
        it = runtime.Interpreter.from_file(path)
        wrong = 0
        for i in range(len(X)):
            it.set_input(X[i].reshape(1, 640).astype(np.int8), 0)
            it.invoke()
            wrong += int(not np.array_equal(it.get_output(0).astype(np.int64).ravel(), ref[i]))
        return name, "TFLite Micro", len(X), wrong
    import tensorflow as tf
    it = tf.lite.Interpreter(model_path=path, experimental_op_resolver_type=tf.lite.experimental.OpResolverType.BUILTIN_REF,
                             experimental_preserve_all_tensors=True)
    it.allocate_tensors()
    inp = it.get_input_details()[0]
    t = last_index(g)
    wrong = 0
    for i in range(len(X)):
        it.set_tensor(inp["index"], X[i].astype(np.int8).reshape(inp["shape"]))
        it.invoke()
        wrong += int(not np.array_equal(it.get_tensor(t).astype(np.int64).ravel(), ref[i]))
    return name, "TFLite reference kernels", len(X), wrong


def score_task(args):
    name, sn, *own_scale = args
    g, B = model_ctx(name)
    d = load_inputs(name, bool(own_scale))
    sc = SHORTCUTS.get(sn, {})
    Y, wraps = logits(g, d["X"], sc, B)
    assert Y.min() >= -128 and Y.max() <= 127
    return name, sn, Y.astype(np.int8), wraps                # int8: the outputs are int8 values; keeps the transfer small


def summarise(name, g, d, ref, Y, wraps):
    acc_rep = MODELS[name][3]
    r = dict(values_changed=int((Y != ref).sum()), values=int(ref.size), inputs_changed=int((Y != ref).any(1).sum()), wraps=wraps)
    if name == "ad":
        s0, s1 = ad_scores(g, ref, d["F"]), ad_scores(g, Y, d["F"])
        y = d["anomalous"]
        thr = youden(y, s0)
        flips = int(((s0 >= thr) != (s1 >= thr)).sum())
        n = len(y)
        a0, a1 = auc(y, s0), auc(y, s1)
        rng = np.random.default_rng(1)
        diffs = []
        for _ in range(2000):
            idx = rng.integers(0, n, n)
            if len(set(y[idx])) < 2:
                continue
            diffs.append(auc(y[idx], s1[idx]) - auc(y[idx], s0[idx]))
        r.update(decision="recording anomalous at the reference's Youden threshold", threshold=thr, decisions=n, flips=flips,
                 flip_rate=flips / n, flip_ci95=wilson(flips, n), auc_ref=a0, auc=a1, d_auc=a1 - a0,
                 d_auc_ci95=[float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))])
        r["accuracy_changing"] = abs(a1 - a0) >= 0.005
    else:
        c0, c1 = ref.argmax(1), Y.argmax(1)
        n = len(c0)
        flips = int((c0 != c1).sum())
        r.update(decision="top-1 class", decisions=n, flips=flips, flip_rate=flips / n, flip_ci95=wilson(flips, n))
        if acc_rep:
            lab = d["labels"]
            k0, k1 = c0 == lab, c1 == lab
            b, c = int((k0 & ~k1).sum()), int((~k0 & k1).sum())
            r.update(acc_ref=float(k0.mean()), acc=float(k1.mean()), d_acc_pp=100.0 * float(k1.mean() - k0.mean()), mcnemar_p=mcnemar_p(b, c))
            r["accuracy_changing"] = abs(r["d_acc_pp"]) >= 0.1
        else:
            r["accuracy_changing"] = None
    r["cls"] = "equal" if r["values_changed"] == 0 else ("silent" if r["flips"] == 0 else "decision-changing")
    return r


def main():
    cmd = sys.argv[1]
    gate = os.path.join(HERE, "..", "docs", "ABLATION_GATES.md")
    gsha = hashlib.sha256(open(gate, "rb").read()).hexdigest()
    assert gsha == open(os.path.join(HERE, "..", "docs", "ABLATION_GATES.sha256")).read().split()[0], "gate file is not the frozen one"
    print(f"Part B ({cmd}), docs/ABLATION_GATES.md sha256 {gsha[:16]} (frozen)", flush=True)
    names = list(MODELS)
    if cmd == "inputs":
        build_inputs()
        return
    if cmd == "v3":
        with Pool(4) as pool:
            res = pool.map(v3_task, names)
        ok_id = all(s for _, s, _ in res)
        per = {}
        for name, same, ch in res:
            print(f"V3 {name}: identity = hopcim_flow.forward: {same}; values changed on 1,000 random inputs: {ch}")
            for sn, c in ch.items():
                per[sn] = per.get(sn, 0) + c
        dead = [sn for sn, c in per.items() if c == 0]
        print(f"V3: identity equal on every model: {ok_id}; shortcuts that changed nothing on any model: {dead or 'none'}")
        print("V3 PASS" if ok_id and not dead else "V3 FAIL")
        json.dump(dict(gate_sha256=gsha, v3=[dict(model=n, identity_equal=s, changed=c) for n, s, c in res]),
                  open(os.path.join(HERE, "flow_results", "ablation_v3.json"), "w"), indent=1)
        return
    own = cmd == "erratum"
    if own:
        names = ERRATUM
        with Pool(3) as pool:
            res1 = pool.starmap(v1_task, [(n, True) for n in names], chunksize=1)
        for name, ref, n, wrong in res1:
            print(f"V1 (own scale) {name}: exact model against {ref}, {n} real inputs: {wrong} with a different output", flush=True)
        if any(w for *_, w in res1):
            sys.exit("V1 FAIL: stop and report")
    if cmd == "v1":
        with Pool(4) as pool:
            res = []
            for r in pool.imap(v1_task, names, chunksize=1):
                res.append(r)
                name, ref, n, wrong = r
                print(f"V1 {name}: exact model against {ref}, {n} real inputs: {wrong} with a different output", flush=True)
        print("V1 PASS" if all(w == 0 for *_, w in res) else "V1 FAIL: stop and report (gate section 3)")
        json.dump(dict(gate_sha256=gsha, v1=[dict(model=a, reference=b, inputs=c, wrong=d) for a, b, c, d in res]),
                  open(os.path.join(HERE, "flow_results", "ablation_v1.json"), "w"), indent=1)
        return
    if cmd == "score" or own:
        tasks = []
        for name in names:
            g = hf.parse(MODELS[name][0])
            tasks += [(name, "ref") + (True,) * own] + [(name, sn) + (True,) * own for sn in SHORTCUTS if applies(sn, g)]
        with Pool(4) as pool:
            out = pool.map(score_task, tasks, chunksize=1)
        Ys = {(n, s): (Y.astype(np.int64), w) for n, s, Y, w in out}
        res = dict(gate_sha256=gsha, models={})
        for name in names:
            g = hf.parse(MODELS[name][0])
            d = load_inputs(name, own)
            ref = Ys[(name, "ref")][0]
            M = dict(model=os.path.basename(MODELS[name][0]), model_sha256=hashlib.sha256(open(MODELS[name][0], "rb").read()).hexdigest(),
                     inputs=int(len(ref)), shortcuts={})
            if MODELS[name][3] and name != "ad":
                M["accuracy_ref"] = float((ref.argmax(1) == d["labels"]).mean())
            for sn in SHORTCUTS:
                if (name, sn) in Ys:
                    M["shortcuts"][sn] = summarise(name, g, d, ref, *Ys[(name, sn)])
            res["models"][name] = M
            for sn, r in M["shortcuts"].items():
                extra = (f" AUC {r['auc_ref']:.4f}->{r['auc']:.4f} ({r['d_auc']:+.4f}, 95 % {r['d_auc_ci95'][0]:+.4f}..{r['d_auc_ci95'][1]:+.4f})"
                         if name == "ad" else (f" acc {100 * r['acc_ref']:.2f}->{100 * r['acc']:.2f} % ({r['d_acc_pp']:+.2f} pp, McNemar p {r['mcnemar_p']:.3g})"
                                               if "acc" in r else ""))
                print(f"{name:13} {sn:14} {r['cls']:18} values {r['values_changed']}/{r['values']} inputs {r['inputs_changed']} "
                      f"decisions {r['flips']}/{r['decisions']} ({100 * r['flip_rate']:.2f} %, 95 % {100 * r['flip_ci95'][0]:.2f}..{100 * r['flip_ci95'][1]:.2f})"
                      f"{extra}{' wraps ' + str(r['wraps']) if sn in ('S6', 'S6b') else ''}", flush=True)
        out_name = "ablation_exact_own_scale.json" if own else "ablation_exact.json"
        if own:
            res["v1"] = [dict(model=a, reference=b, inputs=c, wrong=e) for a, b, c, e in res1]
        json.dump(res, open(os.path.join(HERE, "flow_results", out_name), "w"), indent=1)
        print("written model/flow_results/" + out_name)


if __name__ == "__main__":
    main()

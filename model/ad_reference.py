#!/usr/bin/env python3
"""Expected outputs of MLPerf Tiny's anomaly detection network, fixed before its RTL (docs/AD_GATES.md): TensorFlow Lite MICRO's outputs on
  real    every window (196 per recording) of the benchmark's 248 official recordings, in the order of y_labels.csv, and
  stress  2,000 made inputs: the two constant extremes, 18 two-level patterns, and uniform random int8 (seed 20261217).
Writes model/ad_reference.json: SHA-256 of inputs and outputs, the AUC, and the 20 windows whose every layer is compared. With a folder as argument the
arrays are saved there too (for the bench; never committed: the recordings are CC BY-NC-SA 4.0).
  ~/venvs/kwsgate/bin/python model/ad_reference.py [folder]"""
import csv
import hashlib
import json
import os
import sys
import wave

import numpy as np

sys.path.append(os.path.expanduser("~/venvs/mlperf_tiny/lib/python3.10/site-packages"))            # tflite_micro only (last on the path)
import hopcim_flow as hf  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.expanduser("~/APlus_Project/mlperf_tiny/")
B = T + "tiny/benchmark/"
MODEL, TEST = B + "training/anomaly_detection/trained_models/ad01_int8.tflite", T + "data_toycar/test/"
SPECIAL = -88337                                            # the last layer's accumulator value on which desktop TFLite differs from TFLite Micro


def mel_basis(sr=16000, n_fft=1024, n=128):                 # librosa 0.6: Slaney scale and norm
    f_sp, lo, step = 200 / 3, 1000.0, np.log(6.4) / 27
    top = lo / f_sp + np.log(sr / 2 / lo) / step
    m = np.linspace(0, top, n + 2)
    f = np.where(m < lo / f_sp, f_sp * m, lo * np.exp(step * (m - lo / f_sp)))
    d, r = np.diff(f), f[:, None] - np.linspace(0, sr / 2, 1 + n_fft // 2)[None]
    return np.maximum(0, np.minimum(-r[:-2] / d[:-1, None], r[2:] / d[1:, None])) * (2 / (f[2:] - f[:-2]))[:, None]


MB, WIN = mel_basis(), 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(1024) / 1024)


def features(path):
    """The benchmark's features: 128 log-mel bands (n_fft 1024, hop 512), frames 50..249, 5 frames per window: 196 x 640 float32."""
    with wave.open(path) as w:
        assert (w.getframerate(), w.getsampwidth(), w.getnchannels()) == (16000, 2, 1)
        y = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768
    y = np.pad(y, 512, mode="reflect")
    n = 1 + (len(y) - 1024) // 512
    s = np.abs(np.fft.rfft(y[np.arange(n)[:, None] * 512 + np.arange(1024)] * WIN, axis=1)) ** 2
    lm = 10 * np.log10(s @ MB.T + sys.float_info.epsilon)[50:250]
    return np.stack([lm[t:t + 5].ravel() for t in range(196)]).astype(np.float32)


def quantise(x, t):                                         # TFLite's QUANTIZE: half away from zero
    q = x / np.float32(t["scale"][0])
    return np.clip(np.where(q >= 0, np.floor(q + 0.5), np.ceil(q - 0.5)) + int(t["zp"][0]), -128, 127).astype(np.int8)


def last_acc(g, x):
    """The last layer's accumulators (integer model), and the output."""
    x = x.astype(np.int64)
    for op in g["ops"]:
        xi, w, b = op["inputs"][:3]
        y = op["outputs"][0]
        acc = (x - int(xi["zp"][0])) @ w["data"].T + b["data"]
        q, s = hf.requant_params(xi, w, y, w["data"].shape[0])
        lo, hi = hf.act_range(op["opt"].get("act"), y)
        x = np.clip(hf.mbqm(acc, q, s) + int(y["zp"][0]), lo, hi)
    return acc, x


def tflm(it, x):
    out = np.empty_like(x)
    for k in range(len(x)):
        it.set_input(x[k:k + 1], 0)
        it.invoke()
        out[k] = it.get_output(0).ravel()
    return out


if __name__ == "__main__":
    import tflite_micro
    from tflite_micro import runtime
    g, it = hf.parse(MODEL), runtime.Interpreter.from_file(MODEL)
    so, zo = np.float32(g["output"]["scale"][0]), int(g["output"]["zp"][0])
    files = [r[0].replace("_hist_librosa.bin", ".wav") for r in csv.reader(open(B + "evaluation/datasets/ad01/y_labels.csv"))]
    X, Y, score, special, wrong = [], [], [], [], 0
    for i, f in enumerate(files):
        fx = features(TEST + f)
        x = quantise(fx, g["input"])
        y = tflm(it, x)
        acc, m = last_acc(g, x)
        wrong += int((m != y).sum())
        special += [(i, int(k)) for k in np.nonzero((acc == SPECIAL).any(1))[0]]
        score.append(float(np.mean((fx - (y.astype(np.float32) - zo) * so) ** 2)))
        X.append(x)
        Y.append(y)
    X, Y, s = np.concatenate(X), np.concatenate(Y), np.array(score)
    an = np.array([f.startswith("anomaly") for f in files])
    p, q = s[an][:, None], s[~an][None]
    rng = np.random.default_rng(20261217)
    S = rng.integers(-128, 128, (2000, 640), dtype=np.int8)
    S[0], S[1] = -128, 127
    for k in range(18):
        S[2 + k] = np.where((np.arange(640) // 2 ** (k % 9)) % 2 == k // 9, -128, 127)
    SY = tflm(it, S)
    wrong_s = int((last_acc(g, S)[1] != SY).sum())
    layer = [(i, 98) for i in range(0, 250, 25)] + special[:10]
    h = lambda a: hashlib.sha256(a.tobytes()).hexdigest()
    r = dict(model_sha256=hashlib.sha256(open(MODEL, "rb").read()).hexdigest(), tflite_micro=tflite_micro.__version__,
             real=dict(recordings=len(files), windows=len(X), inputs_sha256=h(X), outputs_sha256=h(Y), integer_model_wrong=wrong, auc=float(np.mean((p > q) + 0.5 * (p == q))),
                       windows_with_special_accumulator=len(special)),
             stress=dict(windows=len(S), inputs_sha256=h(S), outputs_sha256=h(SY), integer_model_wrong=wrong_s),
             every_layer_windows=[dict(recording=files[i], window=k) for i, k in layer])
    json.dump(r, open(os.path.join(HERE, "ad_reference.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in r.items() if k != "every_layer_windows"}, indent=1), len(layer), "windows for every layer")
    if len(sys.argv) > 1:
        os.makedirs(sys.argv[1], exist_ok=True)
        np.savez_compressed(os.path.join(sys.argv[1], "ad_reference.npz"), X=X, Y=Y, S=S, SY=SY)

#!/usr/bin/env python3
"""Expected outputs of ARM's DNN-S keyword network (ML-Zoo `dnn_s_quantized.tflite`), fixed before it runs on HopCIM (docs/NET4_GATES.md):
TensorFlow Lite MICRO's outputs of every layer (the last is the logits; the model's SOFTMAX output is hashed too) on
  real    the 4,890 clips of the keyword test set used throughout (kws_gate/data/test, labels in gate2_eval.LABELS order, files sorted), with
          ARM's own features (its data_processing/data_preprocessing.py): 16,000 samples, clipped to +-1, TensorFlow's audio_spectrogram
          (squared magnitude) and mfcc, 40 ms windows, 40 ms stride, 10 coefficients: 25 x 10 = 250; quantised as ARM's
          dnn_s_inference_tflite.py does (x / scale + zero point, numpy round, half to even), then clipped to int8 (the script casts
          without clipping; how many values were clipped is recorded);
  stress  2,000 made inputs: the two constant extremes, 16 two-level patterns, uniform random int8 (seed 20261218).
Also: HopCIM's integer model (model/hopcim_flow.py) on both sets, every layer; the inputs on which the last layer's accumulator takes the value
where desktop TensorFlow Lite differs from TensorFlow Lite Micro (-120412); and, as a check of the feature pipeline only, the share of real
clips whose class equals the label (not a result: other test split and other silence than ARM's 82.11 %).
Writes model/net4_reference.json. With a folder as argument the arrays are saved there too (not committed).
  ~/venvs/kwsgate/bin/python model/net4_reference.py [folder]"""
import glob
import hashlib
import json
import os
import sys

import numpy as np

sys.path.append(os.path.expanduser("~/venvs/mlperf_tiny/lib/python3.10/site-packages"))            # tflite_micro only (last on the path)
import hopcim_flow as hf  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.expanduser("~/APlus_Project/ml_zoo_kws/cnn_dnn_fec0bb5/dnn_s_quantized.tflite")
MODEL_SHA256 = "cbc9be800da22587766862cb99aaed59649d0b0f1d0cc279a24b55c7171211e9"          # = the Git LFS pointer at ML-zoo fec0bb5
KWS = os.path.join(HERE, "..", "..", "kws_gate")
SPECIAL = -120412                                           # the last layer's accumulator value on which desktop TFLite differs from TFLite Micro
ARM_WORDS = ["_silence_", "_unknown_", "yes", "no", "up", "down", "left", "right", "on", "off", "stop", "go"]
SR, WIN, STRIDE, NMFCC = 16000, 640, 640, 10


def files_and_labels():
    sys.path.insert(0, KWS)
    import gate2_eval as gv
    out = []
    for lab in gv.LABELS:
        out += [(p, lab) for p in sorted(glob.glob(os.path.join(gv.TEST, lab, "*.wav")))]
    return out


def features(path):
    import tensorflow as tf
    from tensorflow.python.ops import gen_audio_ops as audio_ops
    wav = audio_ops.decode_wav(tf.io.read_file(path), desired_channels=1, desired_samples=SR)
    a = tf.clip_by_value(wav.audio, -1.0, 1.0)
    s = audio_ops.audio_spectrogram(input=a, window_size=WIN, stride=STRIDE, magnitude_squared=True)
    return audio_ops.mfcc(s, wav.sample_rate, dct_coefficient_count=NMFCC).numpy().reshape(-1)


def quantise(f, t):
    q = np.round(f / np.float32(t["scale"][0]) + int(t["zp"][0]))
    return np.clip(q, -128, 127).astype(np.int8), int(((q < -128) | (q > 127)).sum())


def stress(n=2000, d=250, seed=20261218):
    rng = np.random.default_rng(seed)
    S = rng.integers(-128, 128, (n, d), dtype=np.int8)
    S[0], S[1] = -128, 127
    for k in range(16):
        S[2 + k] = np.where((np.arange(d) // 2 ** (k % 8)) % 2 == k // 8, -128, 127)
    return S


def layers(g, x):
    """HopCIM's integer model, every layer, and the last layer's accumulators."""
    out, x = [], x.astype(np.int64)
    for op in g["ops"]:
        if op["op"] == "SOFTMAX":
            break
        xi, w, b = op["inputs"][:3]
        y = op["outputs"][0]
        acc = (x - int(xi["zp"][0])) @ w["data"].T + b["data"]
        q, s = hf.requant_params(xi, w, y, w["data"].shape[0])
        lo, hi = hf.act_range(op["opt"].get("act"), y)
        x = np.clip(hf.mbqm(acc, q, s) + int(y["zp"][0]), lo, hi)
        out.append(x)
    return out, acc


def tflm(it, g, x):
    """TensorFlow Lite Micro, every tensor kept: the output of every fully connected layer (the last one is the logits), and the model's
    output (SOFTMAX)."""
    idx = [op["outputs"][0]["index"] for op in g["ops"] if op["op"] == "FULLY_CONNECTED"]
    lay = [np.empty((len(x), g["ops"][k]["outputs"][0]["shape"][-1]), np.int8) for k in range(len(idx))]
    sm = np.empty((len(x), 12), np.int8)
    for k in range(len(x)):
        it.set_input(x[k:k + 1], 0)
        it.invoke()
        for j, t in enumerate(idx):
            lay[j][k] = np.asarray(it.GetTensor(t, 0)["tensor_data"]).ravel()
        sm[k] = it.get_output(0).ravel()
    return lay, sm


if __name__ == "__main__":
    import tflite_micro
    from tflite_micro import runtime
    assert hashlib.sha256(open(MODEL, "rb").read()).hexdigest() == MODEL_SHA256
    g = hf.parse(MODEL)
    it = runtime.Interpreter.from_file(MODEL, intrepreter_config=runtime.InterpreterConfig.kPreserveAllTensors)
    assert [o["op"] for o in g["ops"]] == ["FULLY_CONNECTED"] * 4 + ["SOFTMAX"] and g["input"]["shape"] == [1, 250]
    fl = files_and_labels()
    X, clipped = zip(*(quantise(features(p), g["input"]) for p, _ in fl))
    X, clipped = np.stack(X), int(sum(clipped))
    lab = np.array([ARM_WORDS.index(lb) for _, lb in fl])
    S = stress()
    h = lambda a: hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()
    r = dict(model=os.path.basename(MODEL), model_sha256=MODEL_SHA256, tflite_micro=tflite_micro.__version__,
             features=dict(sample_rate=SR, window_samples=WIN, stride_samples=STRIDE, mfcc=NMFCC, source="ARM ML-Zoo dnn_small data_preprocessing.py"))
    every = {}
    for name, A in (("real", X), ("stress", S)):
        TL, SM = tflm(it, g, A)
        L, acc = layers(g, A)
        Y = TL[-1]
        sp = np.nonzero((acc == SPECIAL).any(1))[0]
        r[name] = dict(inputs=len(A), inputs_sha256=h(A), logits_sha256=h(Y), layer_outputs_sha256=[h(t) for t in TL], softmax_sha256=h(SM),
                       integer_model_wrong=[int((a != b).sum()) for a, b in zip(L, TL)], inputs_with_special_accumulator=int(len(sp)))
        every[name] = sp
        if name == "real":
            r[name].update(clipped_input_values=clipped, class_equals_label=float(np.mean(np.argmax(Y, 1) == lab)))      # first maximum of the logits
    pick = [("real", int(i)) for i in range(0, len(X), len(X) // 10)][:10] + [("real", int(i)) for i in every["real"][:10]]
    pick += [("stress", int(i)) for i in list(every["stress"][:10]) + list(range(18)) if ("stress", int(i)) not in pick][:20 - len(pick)]
    r["every_layer_inputs"] = [dict(set=s, index=i) for s, i in pick]
    json.dump(r, open(os.path.join(HERE, "net4_reference.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in r.items() if k != "every_layer_inputs"}, indent=1))
    print(len(pick), "inputs for every layer:", pick)
    if len(sys.argv) > 1:
        os.makedirs(sys.argv[1], exist_ok=True)
        np.savez_compressed(os.path.join(sys.argv[1], "net4_reference.npz"), X=X, S=S, labels=lab)

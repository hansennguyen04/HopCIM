#!/usr/bin/env python3
"""Expected outputs of ARM's CNN-S keyword network (ML-Zoo `cnn_s_quantized.tflite`), fixed before its hardware is built (docs/NET5_GATES.md):
TensorFlow Lite MICRO's outputs of every layer (two convolutions, three fully connected layers; the last is the logits; the model's SOFTMAX
output is hashed too) on
  real    the 4,890 clips of the keyword test set used throughout (kws_gate/data/test, labels in gate2_eval.LABELS order, files sorted), with
          ARM's feature code (its data_processing/data_preprocessing.py, the same file as DNN-S's): TensorFlow's audio_spectrogram (squared
          magnitude) and mfcc, 10 coefficients, 40 ms windows with a 20 ms stride (Hello Edge's CNN setting; the only one that gives the
          model's 49 x 10 input with 40 ms windows); quantised as ARM's cnn_s_inference_tflite.py (x / scale + zero point, numpy round), then
          clipped to int8 (how many values were clipped is recorded);
  stress  2,000 made inputs: the two constant extremes, 16 two-level patterns, uniform random int8 (seed 20261218).
Also: HopCIM's integer model (model/hopcim_flow.py) on both sets, every layer; the program the flow wrote (tb/net5_vec, rule net5), run by
model/gseq_program_model.py as docs/NET5_DESIGN.md specifies the hardware (24-bit result latch), every layer, padded channels included; the inputs on which the last layer's accumulator takes the value where desktop TensorFlow Lite
differs from TensorFlow Lite Micro (-293822); the largest accumulator of every layer; and, as a check of the feature pipeline only, the share of
real clips whose class equals the label (not a result: other test split and other silence than ARM's 90.18 %).
Writes model/net5_reference.json; with a folder as argument the arrays are saved there too (not committed).
  ~/venvs/kwsgate/bin/python model/net5_reference.py [folder]"""
import hashlib
import json
import os
import sys

import numpy as np

import hopcim_flow as hf
import net4_reference as n4                                   # the test clips, ARM's quantisation, TensorFlow Lite Micro's path
import gseq_program_model as pm

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.expanduser("~/APlus_Project/ml_zoo_kws/cnn_dnn_fec0bb5/cnn_s_quantized.tflite")
MODEL_SHA256 = "32d791ecf6e111af33f512f694319e22826829a566d6bd3ffc431028a6d88d4d"          # = the Git LFS pointer at ML-zoo fec0bb5
PROG = os.path.join(HERE, "..", "tb", "net5_vec")
SPECIAL = -293822                                           # the last layer's accumulator value on which desktop TFLite differs from TFLite Micro
SR, WIN, STRIDE, NMFCC = 16000, 640, 320, 10


def features(path):
    import tensorflow as tf
    from tensorflow.python.ops import gen_audio_ops as audio_ops
    wav = audio_ops.decode_wav(tf.io.read_file(path), desired_channels=1, desired_samples=SR)
    a = tf.clip_by_value(wav.audio, -1.0, 1.0)
    s = audio_ops.audio_spectrogram(input=a, window_size=WIN, stride=STRIDE, magnitude_squared=True)
    return audio_ops.mfcc(s, wav.sample_rate, dct_coefficient_count=NMFCC).numpy().reshape(-1)


def compute_ops(g):
    return [o for o in g["ops"] if o["op"] in ("CONV_2D", "FULLY_CONNECTED")]


def layers(g, x):
    """HopCIM's integer model, every conv / FC layer (flattened per input); the last layer's accumulators; the largest |accumulator + bias|
    of every layer."""
    outs, accs, amax = [], [], np.zeros(len(compute_ops(g)), np.int64)
    for xi in x:
        v = hf.forward(g, xi.reshape(g["input"]["shape"]))
        outs.append([v[o["outputs"][0]["index"]].ravel() for o in compute_ops(g)])
        for k, o in enumerate(compute_ops(g)):
            xin = v[o["inputs"][0]["index"]]
            _, acc = hf.conv_like(xin.reshape(xin.shape[-3:]), o, False) if o["op"] == "CONV_2D" else hf.fully_connected(xin, o)
            amax[k] = max(amax[k], int(np.abs(acc).max()))
        accs.append(acc)
    return [np.stack([o[k] for o in outs]) for k in range(len(compute_ops(g)))], np.stack(accs), amax


def tflm(it, g, x):
    """TensorFlow Lite Micro, every tensor kept: the output of every conv / FC layer and the model's output (SOFTMAX)."""
    idx = [o["outputs"][0]["index"] for o in compute_ops(g)]
    lay = [np.empty((len(x), int(np.prod(o["outputs"][0]["shape"]))), np.int8) for o in compute_ops(g)]
    sm = np.empty((len(x), 12), np.int8)
    for k in range(len(x)):
        it.set_input(x[k:k + 1], 0)
        it.invoke()
        for j, t in enumerate(idx):
            lay[j][k] = np.asarray(it.GetTensor(t, 0)["tensor_data"]).ravel()
        sm[k] = it.get_output(0).ravel()
    return lay, sm


def program_check(g, x, TL, latch):
    """The flow's program on the program model against TensorFlow Lite Micro: wrong values per layer (real channels), and padded channels
    that do not hold the clamped zero point."""
    prog = pm.load(PROG)
    out = pm.run(prog, x, latch=latch)
    wrong, pad_wrong = [], 0
    for k, (o, t) in enumerate(zip(compute_ops(g), TL)):
        shp = o["outputs"][0]["shape"]
        if o["op"] == "CONV_2D":
            P, Co = shp[1] * shp[2], shp[3]
            img = out[k].reshape(len(x), P, -1)
            wrong.append(int((img[:, :, :Co].reshape(len(x), -1) != t).sum()))
            pad_wrong += int((img[:, :, Co:] != int(o["outputs"][0]["zp"][0])).sum())
        else:
            wrong.append(int((out[k][:, :t.shape[1]] != t).sum()))
    return wrong, pad_wrong


if __name__ == "__main__":
    import tflite_micro
    from tflite_micro import runtime
    assert hashlib.sha256(open(MODEL, "rb").read()).hexdigest() == MODEL_SHA256
    g = hf.parse(MODEL)
    it = runtime.Interpreter.from_file(MODEL, intrepreter_config=runtime.InterpreterConfig.kPreserveAllTensors)
    assert [o["op"] for o in g["ops"]] == ["RESHAPE", "CONV_2D", "CONV_2D", "RESHAPE"] + ["FULLY_CONNECTED"] * 3 + ["SOFTMAX"]
    assert g["input"]["shape"] == [1, 490]
    fl = n4.files_and_labels()
    X, clipped = zip(*(n4.quantise(features(p), g["input"]) for p, _ in fl))
    X, clipped = np.stack(X), int(sum(clipped))
    assert X.shape[1] == 490
    lab = np.array([n4.ARM_WORDS.index(lb) for _, lb in fl])
    S = n4.stress(d=490)
    h = lambda a: hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()
    prog = json.load(open(os.path.join(PROG, "prog.json")))
    r = dict(model=os.path.basename(MODEL), model_sha256=MODEL_SHA256, tflite_micro=tflite_micro.__version__,
             features=dict(sample_rate=SR, window_samples=WIN, stride_samples=STRIDE, mfcc=NMFCC,
                           source="ARM ML-Zoo cnn_small data_preprocessing.py (= dnn_small's); 40 ms / 20 ms windows as Hello Edge's CNN"),
             program=dict(rule=prog["rule"], files=prog["files"]))
    every = {}
    for name, A in (("real", X), ("stress", S)):
        TL, SM = tflm(it, g, A)
        L, acc, amax = layers(g, A)
        Y = TL[-1]
        sp = np.nonzero((acc == SPECIAL).any(1))[0]
        w24, p24 = program_check(g, A, TL, 24)
        r[name] = dict(inputs=len(A), inputs_sha256=h(A), logits_sha256=h(Y), layer_outputs_sha256=[h(t) for t in TL], softmax_sha256=h(SM),
                       integer_model_wrong=[int((a != b).sum()) for a, b in zip(L, TL)], inputs_with_special_accumulator=int(len(sp)), largest_accumulator=amax.tolist(),
                       program_model_wrong=w24, program_model_padded_channels_wrong=p24)
        every[name] = sp
        if name == "real":
            r[name].update(clipped_input_values=clipped, class_equals_label=float(np.mean(np.argmax(Y, 1) == lab)))      # first maximum of the logits
    pick = [("real", int(i)) for i in range(0, len(X), len(X) // 10)][:10] + [("real", int(i)) for i in every["real"][:10]]
    pick += [("stress", int(i)) for i in list(every["stress"][:10]) + list(range(18)) if ("stress", int(i)) not in pick][:20 - len(pick)]
    r["every_layer_inputs"] = [dict(set=s, index=i) for s, i in pick]
    json.dump(r, open(os.path.join(HERE, "net5_reference.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in r.items() if k != "every_layer_inputs"}, indent=1))
    print(len(pick), "inputs for every layer:", pick)
    if len(sys.argv) > 1:
        os.makedirs(sys.argv[1], exist_ok=True)
        np.savez_compressed(os.path.join(sys.argv[1], "net5_reference.npz"), X=X, S=S, labels=lab)

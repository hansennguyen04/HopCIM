#!/usr/bin/env python3
"""What the board must report for the MLPerf Tiny KWS inputs, from the reference runtime.

For each of the official inputs (MLPerf Tiny's 1,000 KWS test inputs, 49 x 10 int8 MFCC features each,
from EEMBC's energyrunner/datasets/kws01, with y_labels.csv):
  1. TFLite Micro (the runtime of MLPerf Tiny's reference submission; Python package tflite-micro)
     runs kws_ref_model.tflite: its fully connected output (12 int8) and its softmax output (12 int8);
  2. HopCIM's golden model (model/dscnn_int.py, which the RTL, the netlist and the board equal bit for
     bit) gives the fully connected output, and the firmware's softmax (sw/applications/hopcim_mlperf/
     softmax_s8.c, compiled here for the host) turns it into the model output.
Both must agree on every input, for the logits and for the softmax. Writes mlperf/reference_kws01.json:
the expected softmax output of every input, which mlperf/check_session.py compares with the board.

  ~/venvs/mlperf_tiny/bin/python mlperf/reference.py [<dataset dir>]
"""
import csv
import ctypes
import hashlib
import json
import os
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "model"))
import dscnn_int as D                                                      # noqa: E402

DATASET = os.path.join(ROOT, "..", "mlperf_tiny", "energyrunner", "datasets", "kws01")
APP = os.path.join(ROOT, "sw", "applications", "hopcim_mlperf")
OUT = os.path.join(HERE, "reference_kws01.json")


def c_softmax():
    """softmax_s8.c built for the host, with the firmware's parameters (softmax_params.h)."""
    params = {}
    for line in open(os.path.join(APP, "softmax_params.h")):
        p = line.split()
        if len(p) >= 3 and p[0] == "#define" and p[1].startswith("SM_"):
            params[p[1]] = int(p[2].strip("()"))
    lib = os.path.join(tempfile.mkdtemp(), "softmax_s8.so")
    subprocess.run(["gcc", "-O2", "-Wall", "-Wextra", "-shared", "-fPIC", "-o", lib, os.path.join(APP, "softmax_s8.c")], check=True)
    so = ctypes.CDLL(lib)
    so.softmax_s8.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int32, ctypes.c_int, ctypes.c_int32]

    def run(logits):
        x = np.ascontiguousarray(logits, np.int8)
        y = np.zeros(len(x), np.int8)
        so.softmax_s8(x.ctypes.data, y.ctypes.data, len(x), params["SM_INPUT_MULTIPLIER"], params["SM_INPUT_LEFT_SHIFT"],
                      params["SM_DIFF_MIN"])
        return y
    return run, params


def main():
    from tflite_micro import runtime
    data = sys.argv[1] if len(sys.argv) > 1 else DATASET
    rows = list(csv.reader(open(os.path.join(data, "y_labels.csv"))))
    P = np.load(D.PARAMS)
    t_fc = int(P[f"L{int(P['nlayers']) - 1}_tensor"])
    t_sm = int(P["softmax_tensor"])
    interp = runtime.Interpreter.from_file(D.MODEL, intrepreter_config=runtime.InterpreterConfig.kPreserveAllTensors)
    softmax, params = c_softmax()

    out, n_fc_diff, n_sm_diff, n_ref_ok, n_ties, sha = [], 0, 0, 0, 0, hashlib.sha256()
    for name, ncls, label in rows:
        assert int(ncls) == 12
        raw = open(os.path.join(data, name), "rb").read()
        sha.update(name.encode() + raw)
        assert len(raw) == 490, (name, len(raw))
        feat = np.frombuffer(raw, np.int8).reshape(1, 49, 10, 1)
        interp.reset()
        interp.set_input(feat, 0)
        interp.invoke()
        sm_ref = interp.get_output(0).ravel().astype(int)
        fc_ref = np.asarray(interp.GetTensor(t_fc, 0)["tensor_data"]).ravel().astype(int)
        fc = D.forward(feat.reshape(49, 10)).astype(int)
        sm = softmax(fc).astype(int)
        n_fc_diff += int(not np.array_equal(fc, fc_ref))
        n_sm_diff += int(not np.array_equal(sm, sm_ref))
        top = int(np.argmax(sm_ref))                       # numpy: the first index among equal maxima, as the runner
        n_ties += int(np.sum(sm_ref == sm_ref[top]) > 1)
        n_ref_ok += int(top == int(label))
        out.append(dict(file=name, label=int(label), fc=fc.tolist(), softmax=sm_ref.tolist(), top1=top))

    n = len(rows)
    summary = dict(inputs=n, dataset=os.path.relpath(os.path.realpath(data), os.path.realpath(os.path.join(ROOT, ".."))),
                   dataset_sha256=sha.hexdigest(), model_sha256=hashlib.sha256(open(D.MODEL, "rb").read()).hexdigest(),
                   tflite_micro=getattr(__import__("tflite_micro"), "__version__", "?"),
                   softmax_params=params, fc_differ=n_fc_diff, softmax_differ=n_sm_diff,
                   reference_top1_correct=n_ref_ok, reference_top1_percent=round(100 * n_ref_ok / n, 2), top_ties=n_ties)
    json.dump(dict(summary=summary, inputs=out), open(OUT, "w"), indent=0)
    print(f"{n} inputs ({summary['dataset']}, sha256 {summary['dataset_sha256'][:16]})")
    print(f"TFLite Micro {summary['tflite_micro']} vs HopCIM golden model + firmware softmax: "
          f"fully connected output differs on {n_fc_diff}, softmax output on {n_sm_diff}")
    print(f"reference top-1: {n_ref_ok}/{n} = {100 * n_ref_ok / n:.2f} %  (inputs whose top score is tied: {n_ties})")
    print(f"-> {os.path.relpath(OUT, ROOT)}")
    return 0 if n_fc_diff == 0 and n_sm_diff == 0 else 1


if __name__ == "__main__":
    sys.exit(main())

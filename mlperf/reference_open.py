#!/usr/bin/env python3
"""What the board must report in the open division (raw audio in, HopCIM's own integer MFCC).

For each of the 1,000 td_samples inputs (mlperf/make_td_samples.py: the same test clips as the closed
division's kws01, as 16,000 int16 samples): HopCIM's integer front-end (model/mfcc_int.py cim_mfcc_int, which
the window path equals per window, WINDOW_PATH.md) gives the 49 x 10 int8 features, the golden network
(model/dscnn_int.py) the 12 logits, and the firmware's softmax (softmax_s8.c, built for the host) the output.
Also runs TFLite Micro on those integer features, as an independent check of network and softmax.
Writes mlperf/reference_open_kws01.json.

  ~/venvs/mlperf_tiny/bin/python mlperf/reference_open.py [<td_samples dir>]
"""
import csv
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "model"))
sys.path.insert(0, HERE)
import dscnn_int as D                                                      # noqa: E402
import mfcc_int as M                                                       # noqa: E402
from reference import c_softmax                                            # noqa: E402

DATA = os.path.join(ROOT, "..", "mlperf_tiny", "datasets_open", "kws01")
OUT = os.path.join(HERE, "reference_open_kws01.json")


def main():
    from tflite_micro import runtime
    data = sys.argv[1] if len(sys.argv) > 1 else DATA
    rows = [[c.strip() for c in r] for r in csv.reader(open(os.path.join(data, "y_labels.csv")))]
    closed = {e["file"]: e for e in json.load(open(os.path.join(HERE, "reference_kws01.json")))["inputs"]}
    interp = runtime.Interpreter.from_file(D.MODEL)
    softmax, _ = c_softmax()
    out, n_ok, n_diff, n_ref_ok = [], 0, 0, 0
    for name, ncls, label in rows:
        x = np.frombuffer(open(os.path.join(data, name), "rb").read(), "<i2").astype(np.int64)
        assert len(x) == 16000
        feat = np.asarray(M.cim_mfcc_int(x), np.int8).reshape(49, 10)
        fc = D.forward(feat).astype(int)
        sm = softmax(fc).astype(int)
        interp.reset()
        interp.set_input(feat.reshape(1, 49, 10, 1), 0)
        interp.invoke()
        n_diff += int(not np.array_equal(sm, interp.get_output(0).ravel().astype(int)))
        top = int(np.argmax(sm))
        n_ok += int(top == int(label))
        n_ref_ok += int(closed[name]["top1"] == int(label))
        out.append(dict(file=name, label=int(label), fc=fc.tolist(), softmax=sm.tolist(), top1=top))
    n = len(rows)
    summary = dict(inputs=n, hopcim_top1_correct=n_ok, hopcim_top1_percent=round(100 * n_ok / n, 2),
                   reference_features_top1_correct=n_ref_ok, tflite_micro_differs=n_diff)
    json.dump(dict(summary=summary, inputs=out), open(OUT, "w"), indent=0)
    print(f"{n} raw clips: HopCIM integer MFCC + network + softmax, top-1 {n_ok}/{n} = {100 * n_ok / n:.2f} % "
          f"(reference MFCC features, closed division: {n_ref_ok}/{n}); TFLite Micro on the same features differs on {n_diff}")
    print(f"-> {os.path.relpath(OUT, ROOT)}")
    return 0 if n_diff == 0 else 1


if __name__ == "__main__":
    sys.exit(main())

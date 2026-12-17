#!/usr/bin/env python3
"""Cycle prediction of MLPerf Tiny's anomaly detection network (ad01_int8.tflite) on the descriptor-driven sequencer (cim_gseq).

A fully connected layer is a 1 x 1 convolution on a 1 x 1 map. The rule below is therefore the convolution rule of resnet_sched.py (frozen at
b610c36, before any RTL of the second network) with its constants imported, not copied, and no constant changed. Two residuals that the ResNet8 RTL
showed against that rule (docs/NET2_RESULTS.md, N2) are added: +1 cycle for every convolution, and +9 once per run for fetching the first record.
  python model/ad_sched.py <ad01_int8.tflite>     self-check on ResNet8, then the prediction (model/ad_prediction.json)
"""
import hashlib
import json
import os
import sys

import numpy as np

import resnet_sched as rs
from resnet_int import PARAMS
from resnet_sched import BAR, D, DONE, GAT, REL, RQ_LAT, RQ_PER, WB

HERE = os.path.dirname(os.path.abspath(__file__))
PER_LAYER, FIRST = 1, 9                                    # residuals measured on ResNet8
ROWS, COLS, WORD = 64, 16, 8                               # tile rows, tile columns, ACT bytes per word


def gseq_cycles(positions, words, C):
    """go to end of one layer: positions x C chains of len(words) row passes; words[r] = ACT words gathered for row tile r."""
    R, gather_end, passes, res_free, end = len(words), -10, [], 0, 0
    for k in range(positions * R * C):
        r = k % R
        start = max(gather_end + 1, (passes[-2] + REL) if len(passes) >= 2 else 0)
        gather_end = start + words[r] - 1
        p = max(gather_end + GAT + 1, (passes[-1] + D) if passes else 0)
        passes.append(p)
        if r == R - 1:
            rq = max(p + DONE, res_free)
            res_free = rq + (COLS + RQ_PER - 1) // RQ_PER
            end = max(end, res_free + RQ_LAT + WB)
    return end + BAR


def dense(n_in, n_out):
    R, C = -(-n_in // ROWS), -(-n_out // COLS)
    words = [-(-min(ROWS, n_in - ROWS * r) // WORD) for r in range(R)]
    return dict(n_in=n_in, n_out=n_out, R=R, C=C, tiles=R * C, passes=R * C, rule=gseq_cycles(1, words, C))


def self_check():
    """The generic rule gives the frozen prediction of every ResNet8 convolution, and rule + residuals gives the RTL's count."""
    P = np.load(PARAMS)
    frozen = {o["op"]: o["cycles"] for o in json.load(open(os.path.join(HERE, "resnet_prediction.json")))["ops"]}
    rtl = dict(c0=9262, c1=27684, c2=27684, c4=13860, c5=23076, c6=4638, c8=11556, c9=20772, c10=2336)     # docs/NET2_RESULTS.md, N2
    for i, (n, (H, s, _, _)) in enumerate(rs.CONV.items()):
        _, _, words = rs.conv_cycles(n, P)
        c = gseq_cycles((H // s) ** 2, words, -(-P[f"{n}.w"].shape[0] // COLS))
        assert c == frozen[n], (n, c, frozen[n])
        assert c + PER_LAYER + (FIRST if i == 0 else 0) == rtl[n], (n, c, rtl[n])
    return len(rtl)


if __name__ == "__main__":
    import hopcim_flow as hf
    n = self_check()
    print(f"self-check: {n} of {n} ResNet8 convolutions: rule = frozen prediction, rule + residuals = RTL")
    g = hf.parse(sys.argv[1])
    rows, entries, base = [], 0, 0
    for k, op in enumerate(g["ops"]):
        x, w, b = op["inputs"][:3]
        n_out, n_in = w["data"].shape
        q, sh = hf.requant_params(x, w, op["outputs"][0], n_out)
        assert op["op"] == "FULLY_CONNECTED" and len(set(q.tolist())) == 1 and -15 <= sh[0] <= 0 and np.abs(b["data"]).max() < 1 << 23
        r = dict(layer=f"d{k}", **dense(n_in, n_out))
        r["cycles"] = r["rule"] + PER_LAYER + (FIRST if k == 0 else 0)
        r.update(tile_base=base, q=int(q[0]), e=int(-sh[0]), zin=int(x["zp"][0]), zout=int(op["outputs"][0]["zp"][0]), relu=op["opt"].get("act") == "RELU",
                 bias_max=int(np.abs(b["data"]).max()))
        base += r["tiles"]
        entries += COLS * r["C"]
        rows.append(r)
        print(f"{r['layer']}  {n_in:3d} -> {n_out:3d}  R {r['R']:2d}  C {r['C']:2d}  passes {r['passes']:3d}  rule {r['rule']:4d}  predicted {r['cycles']:4d}"
              f"   q {r['q']}  e {r['e']}  bias <= {r['bias_max']}")
    total, rule, passes = (sum(r[k] for r in rows) for k in ("cycles", "rule", "passes"))
    print(f"total predicted {total} cycles (rule alone {rule}); passes {passes}, engine bound {passes * D}; tiles {base}; parameter entries {entries}; "
          f"{total / 15.36e3:.3f} ms at 15.36 MHz")
    json.dump(dict(model_sha256=hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest(), total=total, rule_total=rule, passes=passes, tiles=base,
                   parameter_entries=entries, residuals=dict(per_layer=PER_LAYER, first_record=FIRST), layers=rows),
              open(os.path.join(HERE, "ad_prediction.json"), "w"), indent=1)

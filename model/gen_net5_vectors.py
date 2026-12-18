#!/usr/bin/env python3
"""Vectors of the fifth network (ARM CNN-S) for the generic bench tb/tb_cim_dense.sv built with GCONV (docs/NET5_GATES.md).
G1: the program in tb/net5_vec must be the one the flow wrote, with the SHA-256 frozen in model/net5_prediction.json; this script refuses any other.
Inputs: sim/net5_ref/net5_reference.npz from model/net5_reference.py, with the SHA-256 frozen in model/net5_reference.json. Expected outputs of every
layer: HopCIM's integer model, whose outputs of every layer on both sets must have TensorFlow Lite Micro's SHA-256 (also frozen there), laid out as
the hardware stores them: a convolution's map position by position, its channels padded to the stored width with the output zero point (what
zero weights and zero bias give after the clamp, NET5_DESIGN.md section 3).
Writes tb/net5_vec/win.hex and exp.hex (the 20 inputs named in net5_reference.json, every layer) and sim/net5_all_vec/<set><k>/in.hex and n (all
inputs; sim/net5_check.py hashes the bench's outputs). Neither is committed.
  ~/venvs/kwsgate/bin/python model/gen_net5_vectors.py [shards of the real set, default 16]"""
import hashlib
import json
import os
import shutil
import sys

import numpy as np

import hopcim_flow as hf
import net5_reference as nr
from gen_net4_vectors import hexw, pad_input

HERE = os.path.dirname(os.path.abspath(__file__))
PROG, ALL = os.path.join(HERE, "..", "tb", "net5_vec"), os.path.join(HERE, "..", "sim", "net5_all_vec")
REF = os.path.join(HERE, "..", "sim", "net5_ref", "net5_reference.npz")
h = lambda a: hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def check_program(prog_dir, pred):
    """G1: the files are the flow's, unedited."""
    got = {f: hashlib.sha256(open(os.path.join(prog_dir, f), "rb").read()).hexdigest() for f in pred["files"]}
    bad = [f for f in pred["files"] if got[f] != pred["files"][f]]
    if bad:
        sys.exit(f"G1 FAIL: {bad} differ from model/net5_prediction.json")
    return got


def stored(L, g, pred):
    """Every layer as stored: conv maps (N, positions x stored channels) with the padded channels at the output zero point."""
    out = []
    for o, l, p in zip(nr.compute_ops(g), L, pred["layers"]):
        l = l.astype(np.int8)
        if o["op"] == "CONV_2D":
            shp = o["outputs"][0]["shape"]
            P, Co = shp[1] * shp[2], shp[3]
            Cs = p["n_out"] // P
            m = np.full((len(l), P, Cs), int(o["outputs"][0]["zp"][0]), np.int8)
            m[:, :, :Co] = l.reshape(len(l), P, Co)
            l = m.reshape(len(l), -1)
        assert l.shape[1] == p["n_out"], (p["layer"], l.shape)
        out.append(l)
    return out


def main():
    shards = int(sys.argv[1]) if len(sys.argv) > 1 else 16
    pred = json.load(open(os.path.join(HERE, "net5_prediction.json")))
    ref = json.load(open(os.path.join(HERE, "net5_reference.json")))
    check_program(PROG, pred)
    print("G1: tiles.hex, params.hex, desc.hex, net.hex = the flow's files (SHA-256 as frozen)")
    g = hf.parse(nr.MODEL)
    d = np.load(REF)
    A = {"real": d["X"], "stress": d["S"]}
    for n, a in A.items():
        assert h(a) == ref[n]["inputs_sha256"], n
        L, _, _ = nr.layers(g, a)
        assert [h(x.astype(np.int8)) for x in L] == ref[n]["layer_outputs_sha256"], n               # = TensorFlow Lite Micro, every layer
    nin, nop = 490, len(pred["layers"])
    iw = 2 * -(-nin // 8)
    ew = -(-max(l["n_out"] for l in pred["layers"]) // 4)
    pick = [(e["set"], e["index"]) for e in ref["every_layer_inputs"]]
    X = np.stack([A[s][i] for s, i in pick])
    L = stored(nr.layers(g, X)[0], g, pred)
    open(os.path.join(PROG, "win.hex"), "w").write(hexw(pad_input(X, iw)))
    open(os.path.join(PROG, "exp.hex"), "w").write("".join(hexw(np.concatenate([np.pad(l[i], (0, 4 * ew - l.shape[1])) for l in L]))
                                                              for i in range(len(X))))
    shutil.rmtree(ALL, ignore_errors=True)
    for n, a in A.items():
        m = shards if n == "real" else 4
        for s, part in enumerate(np.array_split(a, m)):
            dd = os.path.join(ALL, f"{n}{s:02d}")
            os.makedirs(dd)
            open(os.path.join(dd, "in.hex"), "w").write(hexw(pad_input(part, iw)))
            open(os.path.join(dd, "n"), "w").write(str(len(part)))
    print(f"{len(X)} inputs with every layer ({nop} layers, {sum(l['n_out'] for l in pred['layers']) * len(X)} bytes); "
          f"{len(A['real'])} real in {shards} shards, {len(A['stress'])} stress in 4; every layer of both sets = TensorFlow Lite Micro (SHA-256)")


if __name__ == "__main__":
    main()

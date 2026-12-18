#!/usr/bin/env python3
"""Vectors of the fourth network (ARM DNN-S) for the generic dense bench tb/tb_cim_dense.sv (docs/NET4_GATES.md).
N1: the program in tb/net4_vec must be the one the flow wrote, with the SHA-256 frozen in model/net4_prediction.json; this script refuses any other.
Inputs: sim/net4_ref/net4_reference.npz from model/net4_reference.py, with the SHA-256 frozen in model/net4_reference.json. Expected outputs of every
layer: HopCIM's integer model, whose outputs of every layer on both sets must have TensorFlow Lite Micro's SHA-256 (also frozen there).
Writes tb/net4_vec/win.hex and exp.hex (the 20 inputs named in net4_reference.json, every layer) and sim/net4_all_vec/<set><k>/in.hex and n (all
inputs; sim/net4_check.py hashes the bench's outputs). Neither is committed.
  ~/venvs/kwsgate/bin/python model/gen_net4_vectors.py [shards of the real set, default 16]"""
import hashlib
import json
import os
import shutil
import sys

import numpy as np

import hopcim_flow as hf
import net4_reference as nr

HERE = os.path.dirname(os.path.abspath(__file__))
PROG, ALL = os.path.join(HERE, "..", "tb", "net4_vec"), os.path.join(HERE, "..", "sim", "net4_all_vec")
REF = os.path.join(HERE, "..", "sim", "net4_ref", "net4_reference.npz")
h = lambda a: hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def hexw(a):
    """Bytes to little-endian 32-bit hex words."""
    return "\n".join("%08x" % v for v in np.frombuffer(np.ascontiguousarray(a).astype(np.int8).tobytes(), "<u4")) + "\n"


def check_program(prog_dir, pred):
    """N1: the files are the flow's, unedited."""
    got = {f: hashlib.sha256(open(os.path.join(prog_dir, f), "rb").read()).hexdigest() for f in pred["files"]}
    bad = [f for f in pred["files"] if got[f] != pred["files"][f]]
    if bad:
        sys.exit(f"N1 FAIL: {bad} differ from model/net4_prediction.json")
    return got


def pad_input(x, n_words):
    """One input as whole 64-bit ACT words (zero bytes after the last input)."""
    out = np.zeros((len(x), n_words * 4), np.int8)
    out[:, :x.shape[1]] = x
    return out


def main():
    shards = int(sys.argv[1]) if len(sys.argv) > 1 else 16
    pred = json.load(open(os.path.join(HERE, "net4_prediction.json")))
    ref = json.load(open(os.path.join(HERE, "net4_reference.json")))
    check_program(PROG, pred)
    print("N1: tiles.hex, params.hex, desc.hex, net.hex = the flow's files (SHA-256 as frozen)")
    g = hf.parse(nr.MODEL)
    d = np.load(REF)
    A = {"real": d["X"], "stress": d["S"]}
    for n, a in A.items():
        assert h(a) == ref[n]["inputs_sha256"], n
        L, _ = nr.layers(g, a)
        assert [h(x.astype(np.int8)) for x in L] == ref[n]["layer_outputs_sha256"], n               # = TensorFlow Lite Micro, every layer
    nin, nop = pred["layers"][0]["n_in"], len(pred["layers"])
    iw = 2 * -(-nin // 8)
    ew = -(-max(l["n_out"] for l in pred["layers"]) // 4)
    pick = [(e["set"], e["index"]) for e in ref["every_layer_inputs"]]
    X = np.stack([A[s][i] for s, i in pick])
    L, _ = nr.layers(g, X)
    open(os.path.join(PROG, "win.hex"), "w").write(hexw(pad_input(X, iw)))
    open(os.path.join(PROG, "exp.hex"), "w").write("".join(hexw(np.concatenate([np.pad(l[i].astype(np.int8), (0, 4 * ew - l.shape[1])) for l in L]))
                                                              for i in range(len(X))))
    shutil.rmtree(ALL, ignore_errors=True)
    for n, a in A.items():
        m = shards if n == "real" else 4
        for s, part in enumerate(np.array_split(a, m)):
            dd = os.path.join(ALL, f"{n}{s:02d}")
            os.makedirs(dd)
            open(os.path.join(dd, "in.hex"), "w").write(hexw(pad_input(part, iw)))
            open(os.path.join(dd, "n"), "w").write(str(len(part)))
    print(f"{len(X)} inputs with every layer ({nop} layers, {sum(l['n_out'] for l in pred['layers']) * len(X)} values); "
          f"{len(A['real'])} real in {shards} shards, {len(A['stress'])} stress in 4; every layer of both sets = TensorFlow Lite Micro (SHA-256)")


if __name__ == "__main__":
    main()

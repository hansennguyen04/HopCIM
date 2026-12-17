#!/usr/bin/env python3
"""Vectors of the anomaly detection network for cim_gseq's dense mode (docs/AD_GATES.md): tiles, parameters, records, the 20 windows whose every
layer is compared, and the two full sets in shards. The inputs must have the SHA-256 frozen in model/ad_reference.json.
  ~/venvs/kwsgate/bin/python model/gen_ad_vectors.py [shards, default 16]      writes tb/ad_vec and sim/ad_all_vec (neither is committed)"""
import json
import os
import shutil
import sys

import numpy as np

import ad_reference as ar
import hopcim_flow as hf

HERE = os.path.dirname(os.path.abspath(__file__))
VEC, ALL = os.path.join(HERE, "..", "tb", "ad_vec"), os.path.join(HERE, "..", "sim", "ad_all_vec")


def words(a):
    """Bytes to little-endian 32-bit hex words."""
    return "\n".join("%08x" % v for v in np.frombuffer(np.ascontiguousarray(a).astype(np.int8).tobytes(), "<u4")) + "\n"


def layers(g, x):
    out, x = [], x.astype(np.int64)
    for op in g["ops"]:
        xi, w, b = op["inputs"][:3]
        y = op["outputs"][0]
        q, s = hf.requant_params(xi, w, y, w["data"].shape[0])
        lo, hi = hf.act_range(op["opt"].get("act"), y)
        x = np.clip(hf.mbqm((x - int(xi["zp"][0])) @ w["data"].T + b["data"], q, s) + int(y["zp"][0]), lo, hi)
        out.append(x)
    return out


def main():
    shards = int(sys.argv[1]) if len(sys.argv) > 1 else 16
    g, pred, ref = hf.parse(ar.MODEL), json.load(open(os.path.join(HERE, "ad_prediction.json"))), json.load(open(os.path.join(HERE, "ad_reference.json")))
    for d in (VEC, ALL):
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
    tiles, prm, desc = np.zeros((pred["tiles"], 64, 16), np.int8), np.zeros((pred["parameter_entries"], 3), np.int64), []
    entry = 0
    for k, (op, l) in enumerate(zip(g["ops"], pred["layers"])):
        w, b = op["inputs"][1]["data"], op["inputs"][2]["data"]                     # w: outputs x inputs
        R, C, base = l["R"], l["C"], l["tile_base"]
        full = np.zeros((64 * R, 16 * C), np.int8)
        full[:l["n_in"], :l["n_out"]] = w.T
        for r in range(R):
            for c in range(C):
                tiles[base + r * C + c] = full[64 * r:64 * r + 64, 16 * c:16 * c + 16]
        assert entry % 16 == 0
        prm[entry:entry + l["n_out"]] = np.stack([b, np.full(l["n_out"], l["q"]), np.full(l["n_out"], l["e"])], 1)
        cin = {8: 0, 16: 1, 32: 2}.get(l["n_in"], 3)
        assert cin != 3 or l["n_in"] % 64 == 0
        src, dst = k % 2, 1 - k % 2                                                 # two ACT banks in turn; the input is in bank 0, so is the last output
        desc.append([(cin << 4) | (src << 8) | (dst << 10) | (int(l["relu"]) << 12) | (R << 19),
                     ((l["zin"] & 255) << 8) | ((l["zout"] & 255) << 16), 0, 0, 0, 0, 1 | (C << 1) | (base << 7) | ((entry // 16) << 16), 0])
        entry += 16 * C
    open(f"{VEC}/tiles.hex", "w").write(words(tiles))
    open(f"{VEC}/params.hex", "w").write("\n".join("%08x" % (int(v) & 0xFFFFFFFF) for v in prm.reshape(-1)) + "\n")
    open(f"{VEC}/desc.hex", "w").write("\n".join("%08x" % v for d in desc for v in d) + "\n")
    files = [r[0].replace("_hist_librosa.bin", ".wav") for r in ar.csv.reader(open(ar.B + "evaluation/datasets/ad01/y_labels.csv"))]
    X = np.concatenate([ar.quantise(ar.features(ar.TEST + f), g["input"]) for f in files])
    rng = np.random.default_rng(20261217)
    S = rng.integers(-128, 128, (2000, 640), dtype=np.int8)
    S[0], S[1] = -128, 127
    for k in range(18):
        S[2 + k] = np.where((np.arange(640) // 2 ** (k % 9)) % 2 == k // 9, -128, 127)
    for a, n in ((X, "real"), (S, "stress")):
        assert ar.hashlib.sha256(a.tobytes()).hexdigest() == ref[n]["inputs_sha256"], n
    pick = np.array([files.index(e["recording"]) * 196 + e["window"] for e in ref["every_layer_windows"]])
    L = layers(g, X[pick])
    open(f"{VEC}/win.hex", "w").write(words(X[pick]))
    open(f"{VEC}/exp.hex", "w").write("".join(words(np.concatenate([np.pad(v[i], (0, 640 - v.shape[1])) for v in L])) for i in range(len(pick))))
    for n, a in (("real", X), ("stress", S)):
        m = shards if n == "real" else 1
        for s, part in enumerate(np.array_split(a, m)):
            os.makedirs(f"{ALL}/{n}{s:02d}")
            open(f"{ALL}/{n}{s:02d}/in.hex", "w").write(words(part))
            open(f"{ALL}/{n}{s:02d}/n", "w").write(str(len(part)))
    print(f"{pred['tiles']} tiles, {entry} parameter entries, {len(desc)} records, {len(pick)} windows with every layer; {len(X)} real in {shards} shards, {len(S)} stress; input hashes as frozen")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""N3 (docs/NET4_GATES.md): the last layer's outputs the bench wrote for every input of both sets, against TensorFlow Lite Micro's SHA-256 in
model/net4_reference.json.   python3 sim/net4_check.py sim/net4_all_vec"""
import glob
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ref = json.load(open(os.path.join(ROOT, "model", "net4_reference.json")))
n_out = json.load(open(os.path.join(ROOT, "model", "net4_prediction.json")))["layers"][-1]["n_out"]
ok = True
for s in ("real", "stress"):
    data, n = b"", 0
    for d in sorted(glob.glob(os.path.join(sys.argv[1], s + "[0-9]*"))):
        k = int(open(os.path.join(d, "n")).read())
        w = [int(x, 16) for x in open(os.path.join(d, "out.hex")).read().split()]
        per = -(-n_out // 4)
        assert len(w) == k * per, d
        for i in range(k):
            data += b"".join(v.to_bytes(4, "little") for v in w[i * per:(i + 1) * per])[:n_out]
        n += k
    got, want = hashlib.sha256(data).hexdigest(), ref[s]["logits_sha256"]
    same = n == ref[s]["inputs"] and got == want
    ok &= same
    print(f"N3 {s}: {n} inputs, logits SHA-256 {got[:16]}… {'=' if same else '!='} TensorFlow Lite Micro {want[:16]}…")
print("N3 PASS" if ok else "N3 FAIL")

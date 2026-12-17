#!/usr/bin/env python3
"""AD2 (docs/AD_GATES.md): the RTL's output files against the SHA-256 values frozen in model/ad_reference.json. No model runs here.
  python3 sim/ad_check.py [sim/ad_all_vec]"""
import glob
import hashlib
import json
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = sys.argv[1] if len(sys.argv) > 1 else os.path.join(R, "sim", "ad_all_vec")
ref, ok = json.load(open(os.path.join(R, "model", "ad_reference.json"))), True
for n in ("real", "stress"):
    h, size = hashlib.sha256(), 0
    for s in sorted(glob.glob(os.path.join(D, n + "*"))):
        b = b"".join(int(v, 16).to_bytes(4, "little") for v in open(os.path.join(s, "out.hex")).read().split())
        ok &= len(b) == 640 * int(open(os.path.join(s, "n")).read()) and "PASS" in open(os.path.join(s, "run.log")).read().split("\n")
        h.update(b)
        size += len(b)
    same = h.hexdigest() == ref[n]["outputs_sha256"] and size == 640 * ref[n]["windows"]
    ok &= same
    print(f"{n}: {size // 640} windows, {size} output values, SHA-256 {h.hexdigest()[:16]}... {'equals' if same else 'DIFFERS FROM'} the frozen value")
print("AD2 PASS" if ok else "AD2 FAIL")
sys.exit(not ok)

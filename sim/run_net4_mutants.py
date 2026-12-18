#!/usr/bin/env python3
"""N6 (docs/NET4_GATES.md): four broken programs, each made from the flow's files and each to be reported wrong by the bench's every-layer check (N2).
  (a) non-zero weights in the unused rows of d1's last row tile (rows 144 to 191: the words gathered beyond the vector then count)
  (b) d0's input zero point 99 instead of 100
  (c) d3's right shift 8 instead of 9
  (d) d1's record with 2 row tiles instead of 3
Needs sim/obj_net4/Vtb_cim_dense (sim/run_net4_tb.sh). Writes sim/net4_mut/<m>/ and sim/logs/net4_mutants.log.   python3 sim/run_net4_mutants.py"""
import json
import os
import re
import shutil
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROG, MUT, BIN = os.path.join(ROOT, "tb", "net4_vec"), os.path.join(ROOT, "sim", "net4_mut"), os.path.join(ROOT, "sim", "obj_net4", "Vtb_cim_dense")
pred = json.load(open(os.path.join(ROOT, "model", "net4_prediction.json")))
L = {l["layer"]: l for l in pred["layers"]}


def edit(name, f, fn):
    lines = open(os.path.join(MUT, name, f)).read().split()
    fn(lines)
    open(os.path.join(MUT, name, f), "w").write("\n".join(lines) + "\n")


def a(lines):                                       # tiles: tile t, row r = words 256 t + 4 r .. + 3
    d1 = L["d1"]
    for c in range(d1["C"]):
        t = d1["tile_base"] + (d1["R"] - 1) * d1["C"] + c
        for r in range(d1["n_in"] - 64 * (d1["R"] - 1), 64):
            for k in range(4):
                lines[256 * t + 4 * r + k] = "01010101"


def b(lines):                                       # records: 8 words each; word 1 = zin << 8 | zout << 16
    w = int(lines[1], 16)
    assert (w >> 8) & 255 == L["d0"]["zin"] & 255
    lines[1] = "%08x" % ((w & ~(255 << 8)) | ((L["d0"]["zin"] - 1) & 255) << 8)


def c(lines):                                       # parameters: 3 words per entry (bias, multiplier, right shift)
    d3 = L["d3"]
    for e in range(d3["entry"], d3["entry"] + d3["n_out"]):
        assert int(lines[3 * e + 2], 16) == 9
        lines[3 * e + 2] = "%08x" % 8


def d(lines):                                       # record word 0: R in bits 22..19
    w = int(lines[8], 16)
    assert (w >> 19) & 15 == L["d1"]["R"] == 3
    lines[8] = "%08x" % ((w & ~(15 << 19)) | (2 << 19))


MUTANTS = {"a": ("tiles.hex", a, "non-zero weights in the unused rows of d1's last row tile"), "b": ("desc.hex", b, "d0's input zero point 99 instead of 100"),
           "c": ("params.hex", c, "d3's right shift 8 instead of 9"), "d": ("desc.hex", d, "d1's record with 2 row tiles instead of 3")}
out, caught = [], 0
for m, (f, fn, what) in MUTANTS.items():
    shutil.rmtree(os.path.join(MUT, m), ignore_errors=True)
    shutil.copytree(PROG, os.path.join(MUT, m))
    edit(m, f, fn)
    r = subprocess.run([BIN, f"+PDIR={os.path.join(MUT, m)}"], cwd=ROOT, capture_output=True, text=True, timeout=1800).stdout
    n2 = re.search(r"^N2 .*?: (\d+) errors", r, re.M)
    err = int(n2.group(1)) if n2 else -1
    ok = err > 0 and "\nFAIL" in r
    caught += ok
    out.append(f"N6 ({m}) {what}: {err} wrong values -> {'caught' if ok else 'NOT CAUGHT'}")
    print(out[-1])
out.append(f"N6 {'PASS' if caught == len(MUTANTS) else 'FAIL'}: {caught} of {len(MUTANTS)} caught")
print(out[-1])
open(os.path.join(ROOT, "sim", "logs", "net4_mutants.log"), "w").write("\n".join(out) + "\n")

#!/usr/bin/env python3
"""Broken variants of the dense mode (docs/AD_GATES.md, AD6). (a) to (d): caught if the bench of every layer does not print PASS within 300 s.
(e) desktop TensorFlow Lite's multiplier in the last layer: the real set must give exactly 222 wrong output values against the unbroken RTL's
outputs, which sim/ad_check.py has compared with the frozen SHA-256.   python3 sim/run_ad_mutants.py   (after sim/run_ad_tb.sh all)"""
import glob
import os
import shutil
import subprocess
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
M, OBJ = os.path.join(R, "sim", "ad_mut"), os.path.join(R, "sim", "obj_ad", "Vtb_cim_ad")
PKG = os.path.expanduser("~/APlus_Project/planenest/hw/x-heep/hw/core-v-mini-mcu/include/xheep_obi_pkg.sv")
SRC = "nor_flash cim_engine cim_fe mfcc_ded cim_log2fix16 cim_seq pdm_dec cim_audio cim_gseq cim_endpoint".split()
RTL = [("a row tile ignored in the gather address", "11'({g_r, g_w})", "11'(g_w)"),
       ("b column counter wraps at 8", "i_c <= i_c + CW'(1);", "i_c <= CW'(3'(i_c + CW'(1)));"),
       ("c accumulate flag dropped", "assign accum_o = (i_r != RW'(0));", "assign accum_o = 1'b0;")]


def bench(d, exe):
    try:
        p = subprocess.run([exe], cwd=d, capture_output=True, text=True, timeout=300)
        out = p.stdout
    except subprocess.TimeoutExpired:
        out = "TIMEOUT"
    open(d + "/run.log", "w").write(out)
    s = [x for x in out.split("\n") if x.startswith("AD1")]
    return "PASS" not in out.split("\n"), (s or [out[-80:]])[0]


def main():
    shutil.rmtree(M, ignore_errors=True)
    good = open(os.path.join(R, "rtl", "cim_gseq.sv")).read()
    res = []
    for name, a, b in RTL:
        assert good.count(a) == 1, (name, good.count(a))
        d = f"{M}/{name[0]}"
        os.makedirs(d + "/tb")
        shutil.copytree(R + "/rtl", d + "/rtl")
        os.symlink(R + "/tb/ad_vec", d + "/tb/ad_vec")
        open(d + "/rtl/cim_gseq.sv", "w").write(good.replace(a, b))
        cmd = ["verilator", "--binary", "--timing", "-Wno-fatal", "-j", "8", "-O2", "--top-module", "tb_cim_ad", "-Mdir", d + "/obj", "-MAKEFLAGS", "OBJCACHE=", "-I" + d + "/rtl", PKG,
               *[f"{d}/rtl/{m}.sv" for m in SRC], R + "/tb/tb_cim_ad.sv"]
        b_ = subprocess.run(cmd, capture_output=True, text=True)
        open(d + "/build.log", "w").write(b_.stdout + b_.stderr)
        assert b_.returncode == 0, name
        res.append((name, *bench(d, d + "/obj/Vtb_cim_ad")))
    d = M + "/d"                                                                  # each layer takes the previous layer's parameter base
    os.makedirs(d + "/tb")
    shutil.copytree(R + "/tb/ad_vec", d + "/tb/ad_vec")
    w = [int(x, 16) for x in open(d + "/tb/ad_vec/desc.hex").read().split()]
    old = [w[8 * k + 6] >> 16 & 127 for k in range(10)]
    for k in range(1, 10):
        w[8 * k + 6] = w[8 * k + 6] & ~(127 << 16) | old[k - 1] << 16
    open(d + "/tb/ad_vec/desc.hex", "w").write("\n".join("%08x" % x for x in w) + "\n")
    res.append(("d parameter base of the previous layer", *bench(d, OBJ)))
    d = M + "/e"
    os.makedirs(d + "/tb")
    shutil.copytree(R + "/tb/ad_vec", d + "/tb/ad_vec")
    p = open(d + "/tb/ad_vec/params.hex").read().split()
    n = sum(x == "%08x" % 1462485049 for x in p)
    open(d + "/tb/ad_vec/params.hex", "w").write("\n".join("%08x" % 1462485078 if x == "%08x" % 1462485049 else x for x in p) + "\n")
    assert n == 640, n
    runs = []
    for s in sorted(glob.glob(R + "/sim/ad_all_vec/real*")):
        o = f"{d}/{os.path.basename(s)}"
        os.makedirs(o)
        os.symlink(s + "/in.hex", o + "/in.hex")
        runs.append((s, o, subprocess.Popen([OBJ, "+VDIR=" + o, "+NWIN=" + open(s + "/n").read()], cwd=d, stdout=open(o + "/run.log", "w"))))
    wrong = steps = windows = 0
    for s, o, q in runs:
        q.wait()
        x, y = (b"".join(int(v, 16).to_bytes(4, "little") for v in open(z + "/out.hex").read().split()) for z in (s, o))
        assert len(x) == len(y) == 640 * int(open(s + "/n").read())
        windows += len(x) // 640
        dif = [(i - 256 * (i > 127)) - (j - 256 * (j > 127)) for i, j in zip(x, y) if i != j]
        wrong += len(dif)
        steps = max([steps] + [abs(v) for v in dif])
    res.append(("e desktop TensorFlow Lite's multiplier in the last layer", wrong == 222, f"{wrong} wrong values in {windows} windows (222 required), largest difference {steps}"))
    for name, caught, why in res:
        print(f"{name}: {'CAUGHT' if caught else 'NOT CAUGHT'}   {why}")
    ok = all(r[1] for r in res)
    print("AD6", "PASS" if ok else "FAIL", sum(r[1] for r in res), "of", len(res))
    sys.exit(not ok)


if __name__ == "__main__":
    main()

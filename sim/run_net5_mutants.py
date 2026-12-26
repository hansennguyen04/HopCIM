#!/usr/bin/env python3
"""G6 of docs/NET5_GATES.md: six broken variants, each must be caught.
RTL (copies of rtl/ with one change, the bench rebuilt with GCONV): (a) byte mode always reads lane 0, (b) taps restart at every row tile,
(c) one idle cycle after every vector of the general mode. Programs (copies of the flow's files changed by this script, the unbroken RTL):
(d) c1's SY 440 instead of 448, (e) d2's weight rows packed (30 per position) instead of as stored (32), (f) c0's input zero point 101
instead of 102. (a), (b), (d), (e), (f) are caught if the bench of every layer does not print PASS (G2); (c) if a layer's cycles differ from
the prediction by more than 3 or the total by more than 1 % (G4).     python3 sim/run_net5_mutants.py   (after sim/run_net5_tb.sh)"""
import os
import re
import shutil
import subprocess

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
M, OBJ = os.path.join(R, "sim", "net5_mut"), os.path.join(R, "sim", "obj_net5", "Vtb_cim_dense")
PKG = os.path.expanduser("~/APlus_Project/planenest/hw/x-heep/hw/core-v-mini-mcu/include/xheep_obi_pkg.sv")
SRC = "nor_flash cim_engine cim_fe mfcc_ded cim_log2fix16 cim_seq pdm_dec cim_audio cim_gseq cim_endpoint".split()
VEC = os.path.join(R, "tb", "net5_vec")
RTL = [("a byte mode always reads lane 0", "ar_q[o_src][8*s1_lane +: 8]", "ar_q[o_src][7:0]"),
       ("b taps restart at every row tile",
        "        end else begin                                        // the next tap, in this row tile or the next\n",
        "        end else if (gc_lastw) begin t <= '0; fx <= '0; atap <= '0; arow <= '0; end\n"
        "        else begin                                        // the next tap, in this row tile or the next\n"),
       ("c one idle cycle after every vector of the general mode",
        "  assign g_adv  = g_on && (g_vec || !occ[g_bank]);\n",
        "  logic gc_idle;\n  always_ff @(posedge clk_i) gc_idle <= g_adv && g_lastw && o_gc;\n"
        "  assign g_adv  = g_on && !gc_idle && (g_vec || !occ[g_bank]);\n")]


def bench(d, exe, pdir):
    try:
        out = subprocess.run([exe, "+PDIR=" + pdir], cwd=R, capture_output=True, text=True, timeout=600).stdout
    except subprocess.TimeoutExpired:
        out = "TIMEOUT"
    open(d + "/run.log", "w").write(out)
    lay = [tuple(map(int, x)) for x in re.findall(r"^layer d\d+: (\d+) cycles, predicted (\d+)", out, re.M)]
    tot = re.findall(r"^total: (\d+) cycles, predicted (\d+)", out, re.M)
    g2 = "PASS" in out.split("\n")
    g4 = len(lay) == 5 and all(abs(a - b) <= 3 for a, b in lay) and tot and abs(int(tot[0][0]) - int(tot[0][1])) <= 0.01 * int(tot[0][1])
    s = [x for x in out.split("\n") if x.startswith("N2")]
    return g2, g4, (s or [out[-80:]])[0], [a - b for a, b in lay]


def words(f):
    return [int(x, 16) for x in open(f).read().split()]


def put(f, w):
    open(f, "w").write("\n".join("%08x" % x for x in w) + "\n")


def main():
    shutil.rmtree(M, ignore_errors=True)
    good = open(os.path.join(R, "rtl", "cim_gseq.sv")).read()
    res = []
    for name, a, b in RTL:
        assert good.count(a) == 1, (name, good.count(a))
        d = f"{M}/{name[0]}"
        os.makedirs(d)
        shutil.copytree(R + "/rtl", d + "/rtl")
        open(d + "/rtl/cim_gseq.sv", "w").write(good.replace(a, b))
        cmd = ["verilator", "--binary", "--timing", "-Wno-fatal", "-j", "8", "-O2", "--top-module", "tb_cim_dense", "-GGCONV=1", "-Mdir", d + "/obj",
               "-MAKEFLAGS", "OBJCACHE=", "-I" + d + "/rtl", PKG, *[f"{d}/rtl/{m}.sv" for m in SRC], R + "/tb/tb_cim_dense.sv"]
        p = subprocess.run(cmd, capture_output=True, text=True)
        open(d + "/build.log", "w").write(p.stdout + p.stderr)
        assert p.returncode == 0, name
        res.append((name, "G4" if name[0] == "c" else "G2", *bench(d, d + "/obj/Vtb_cim_dense", VEC)))
    progs = []
    D = words(VEC + "/desc.hex")
    d1 = list(D); assert d1[8 + 3] == 448; d1[8 + 3] = 440                               # record 1 (c1), w3 = SY
    progs.append(("d c1's SY 440 instead of 448", {"desc.hex": d1}))
    T = words(VEC + "/tiles.hex")
    t8 = bytearray(b"".join(x.to_bytes(4, "little") for x in T))                         # tile t, row r, column c: byte 1024 t + 16 r + c
    base, nrt = 42, 32                                                                   # d2: tiles 42 .. 73 (R 32, C 1), 2,048 rows
    rows = [bytes(t8[1024 * (base + k // 64) + 16 * (k % 64):][:16]) for k in range(64 * nrt)]
    assert all(rows[32 * p + c] == bytes(16) for p in range(64) for c in (30, 31))       # the padded channels' rows are zero
    new = [bytes(16)] * (64 * nrt)
    for p in range(64):
        for c in range(30):
            new[30 * p + c] = rows[32 * p + c]
    for k in range(64 * nrt):
        t8[1024 * (base + k // 64) + 16 * (k % 64):1024 * (base + k // 64) + 16 * (k % 64) + 16] = new[k]
    progs.append(("e d2's rows packed (30 per position) instead of as stored", {"tiles.hex": [int.from_bytes(t8[4 * i:4 * i + 4], "little") for i in range(len(T))]}))
    d0 = list(D); assert (d0[1] >> 8) & 255 == 102; d0[1] = d0[1] & ~(255 << 8) | (101 << 8)          # record 0 (c0), w1 [15:8] = zin
    progs.append(("f c0's input zero point 101 instead of 102", {"desc.hex": d0}))
    for name, ch in progs:
        d = f"{M}/{name[0]}"
        shutil.copytree(VEC, d + "/vec")
        for f, w in ch.items():
            put(d + "/vec/" + f, w)
        res.append((name, "G2", *bench(d, OBJ, d + "/vec")))
    ok = True
    for name, gate, g2, g4, line, diff in res:
        caught = (not g4) if gate == "G4" else (not g2)
        ok &= caught
        print(f"G6 ({name}): {'caught' if caught else 'NOT caught'} by {gate}; G2 {'pass' if g2 else 'fail'} ({line}); cycles minus prediction per layer {diff}")
    print("G6 PASS" if ok else "G6 FAIL")


if __name__ == "__main__":
    main()

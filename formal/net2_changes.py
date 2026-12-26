#!/usr/bin/env python3
"""R6 and the first half of R7 of docs/FORMAL_NET2_PLAN.md: ResNet8's real program in RTL simulation, inside the harness of the proof (formal/tb_all.sv).
  python3 formal/net2_changes.py <out dir>      the unchanged design on 4 images, then the nine changes, then a program with an illegal record
Only the two theorems and the assumptions are checked for the nine changes (no helper invariants), so what is reported is the theorem's own statement that fails."""
import os, re, subprocess, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.realpath(sys.argv[1])
FF = "always_ff @(posedge clk_i or negedge rst_ni) if (!rst_ni) "
END = "  assign op_done = ((is_conv || is_fc) && conv_end) || ((o_type == OP_ADD) && add_end) || ((o_type == OP_POOL) && p_done);\n"
ADV = "  assign g_adv  = g_on && (g_vec || !occ[g_bank]);\n"
NK = "(ntaps - 4'(4'(g_r) * c_nt)) : c_nt;"
CHANGES = [  # number, what, macro for the formula, RTL text, its replacement
    (1, "formula with + 36 for + 37", "BAD_36", "", ""),
    (2, "formula with the last pass's w", "BAD_LAST", "", ""),
    (3, "final layer with the general formula (45)", "BAD_FC", "", ""),
    (4, "addition with + 13", "BAD_ADD", "", ""),
    (5, "RTL: one idle cycle after every vector in the older mode", "", ADV, "  logic chg;\n  " + FF + "chg <= 1'b0; else chg <= g_adv && g_lastw && is_conv && !o_dp;\n  assign g_adv  = g_on && !chg && (g_vec || !occ[g_bank]);\n"),
    (6, "RTL: the last row tile always reads a full tile", "", NK, "(o_k3 ? c_nt : ntaps - 4'(4'(g_r) * c_nt)) : c_nt;"),
    (7, "RTL: the final layer converts 8 result pairs instead of 5", "", "  assign rq_npm1 = is_fc ? 3'd4 : 3'd7;\n", "  assign rq_npm1 = 3'd7;\n"),
    (8, "RTL: an addition ends one cycle later", "", END, "  logic chg;\n  " + FF + "chg <= 1'b0; else chg <= add_end;\n" + END.replace("&& add_end", "&& chg")),
    (9, "RTL: pooling ends one cycle later", "", END, "  logic chg;\n  " + FF + "chg <= 1'b0; else chg <= p_done;\n" + END.replace("&& p_done", "&& chg"))]


def build(name, seq, defs, check="--assert"):
    d = f"{OUT}/{name}"; os.makedirs(d, exist_ok=True); open(d + "/cim_gseq.sv", "w").write(seq); src = [f"{R}/{x}" for x in
        ("rtl/nor_flash.sv", "rtl/cim_engine.sv", "formal/contract_all.sv", "formal/gseq_formal_all.sv", "formal/count_all.sv", "formal/count_top_all.sv", "formal/tb_all.sv")]
    cmd = ["verilator", "--binary", "--timing", check, "-Wno-fatal", "-O3", "-j", "4", "-DSIM", "-DRTL", *[f"-D{x}" for x in defs], "--top-module", "tb_all", "-Mdir", d + "/obj", "-MAKEFLAGS", "OBJCACHE=", d + "/cim_gseq.sv", *src]
    subprocess.run(["bash", "-c", 'source "$HOME/APlus_Project/planenest/hw/xheep_env.sh" > /dev/null 2>&1; exec "$@"', "x", *cmd], check=True, stdout=open(d + "/build.log", "w"), stderr=subprocess.STDOUT)
    return d + "/obj/Vtb_all"


def run(exe, *arg): return subprocess.run([exe, *arg], cwd=R, capture_output=True, text=True).stdout


def failed(log):
    e = re.search(r"\[(\d+)\] %Error: .*?:(\d+): Assertion failed in (\S+): ", log); done = re.findall(r"operation (\d+):", log)
    return None if not e else (e[3].split(".")[-1], e[2], len(done))


good = open(f"{R}/rtl/cim_gseq.sv").read(); ok = True
exe = build("unchanged", good, ["INV"]); log = run(exe, "+NIMG=4"); print("unchanged design, all statements and helper invariants in every cycle:")
print("  " + "\n  ".join(l for l in log.split("\n") if l.startswith("image") or "no assertion" in l)); ok &= "4 images: no assertion failed; 0 wrong outputs" in log and log.count(": 155814 cycles") == 4
for n, what, macro, a, b in CHANGES:
    assert not a or good.count(a) == 1, (n, good.count(a))
    log = run(build(f"change{n}", good.replace(a, b) if a else good, [macro] if macro else []), "+NIMG=1"); f = failed(log); ok &= f is not None
    print(f"change {n}, {what}: " + (f"CAUGHT by {f[0]} after {f[2]} of 14 operations" if f else "NOT CAUGHT"), flush=True)
    if n == 6:                                           # and without the checks: no total changes
        t = re.search(r"image 0: (\d+) cycles.* (\d+) wrong", run(build("change6_unchecked", good.replace(a, b), [], "--no-assert"), "+NIMG=1")); print(f"  the same without the checks: {t[1]} cycles, {t[2]} wrong outputs")
log = run(f"{OUT}/unchanged/obj/Vtb_all", "+NIMG=1", "+ILLEGAL"); f = failed(log); ok &= f is not None and f[0] == "e3"
print(f"a program with an illegal record (control): {'stopped by assumption ' + f[0] if f else 'NOT STOPPED'}"); print("PASS" if ok else "FAIL"); sys.exit(not ok)

#!/usr/bin/env python3
"""Q6 of docs/FORMAL_SEQ_PLAN.md: the nine changes, and two extra ones that were added after the first run of this script (docs/FORMAL_SEQ_RESULTS.md).   python3 formal/seq_changes.py <out dir>
Each change is tried in two ways: in simulation, in the harness of the proof, with the theorems only (no helper statements), so what is reported is a theorem that fails in a real run; and in the
proof itself, which must then fail. For the RTL changes the totals of all 84 settings are also counted without the checks. The unchanged design runs with every statement and gives no alarm."""
import os, re, subprocess, sys
F = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(F); OUT = os.path.realpath(sys.argv[1])
REQ = "(bcnt[g_b] == 3'd0))) && g_src;\n"
CHANGES = [  # number, what, macro for the formula, RTL text, its replacement
    (1, "formula with 23 for 22", "BAD_22", "", ""),
    (2, "formula with the engine's constant for the digital unit", "BAD_UNIT", "", ""),
    (3, "formula with 16 results for the final layer", "BAD_FC", "", ""),
    (4, "formula with 95 cycles per feature row", "BAD_ROW", "", ""),
    (5, "RTL: one idle cycle after every input vector", "", REQ, REQ.replace("g_src;", "g_src && !(g_gap && (g_k == 6'd0));") + "  logic g_gap;\n  always_ff @(posedge clk_i) g_gap <= g_req && g_lastc;\n"),
    (6, "RTL: an input bank is released 4 cycles too early", "", "bcnt[i_b]  <= 3'd7;", "bcnt[i_b]  <= 3'd3;"),
    (7, "RTL: the unit's next weights are loaded one vector too early", "", "g1_plast <= (g_p == 7'd124);", "g1_plast <= (g_p == 7'd123);"),
    (8, "RTL: the unit hands over the sums of the other bank", "", "assign dwu_res[i] = acc[gb_q][i];", "assign dwu_res[i] = acc[!gb_q][i];"),
    (9, "RTL: the loudness step ends early when the window is silent", "", "          if (lg_done) begin\n            w_n <= 7'd0;", "          if (lg_done || (lg_v == 15'd1)) begin\n            w_n <= 7'd0;"),
    (10, "extra, RTL: the unit multiplies with the weights of the neighbouring tap", "", "assign wsel = wreg[g1_k];", "assign wsel = wreg[(g1_k == 4'd8) ? 4'd8 : g1_k ^ 4'd1];"),
    (11, "extra, RTL: the last result of a pass with an odd number of results is dropped", "", "q0_v <= d_sw ? d_two : (d_rem != 5'd0);", "q0_v <= d_two;")]


def sim(name, seq, defs, top="tb_seq_all", check="--assert"):
    d = f"{OUT}/{name}"; os.makedirs(d, exist_ok=True); open(d + "/cim_seq.sv", "w").write(seq); own = ["contract_seq.sv", "seq_check.sv", "seq_formal.sv"] + (["seq_pair.sv"] if top == "tb_seq_pair" else []) + [top + ".sv"]
    cmd = ["verilator", "--binary", "--timing", check, "-Wno-fatal", "-O3", "-j", "4", "-DSIM", *[f"-D{x}" for x in defs], f"-I{R}/rtl", "--top-module", top, "-Mdir", d + "/obj", "-MAKEFLAGS", "OBJCACHE=",
           f"{R}/rtl/cim_log2fix16.sv", d + "/cim_seq.sv", f"{R}/rtl/nor_flash.sv", f"{R}/rtl/cim_engine.sv", *[f"{F}/{x}" for x in own]]
    subprocess.run(["bash", "-c", 'source "$HOME/APlus_Project/planenest/hw/xheep_env.sh" > /dev/null 2>&1; exec "$@"', "x", *cmd], check=True, stdout=open(d + "/build.log", "w"), stderr=subprocess.STDOUT)
    return f"{d}/obj/V{top}"


def run(exe, *arg): return subprocess.run([exe, *arg], cwd=R, capture_output=True, text=True).stdout


def failed(log):                                         # the statement's label; for one in a loop, the comment beside it
    e = re.search(r"\[(\d+)\] %Error: (\S+?):(\d+): Assertion failed in (\S+): ", log)
    if not e: return None
    t = open(f"{F}/{os.path.basename(e[2])}").read().split("\n")[int(e[3]) - 1]; c = re.search(r"/\* (\w+) \*/", t); d = re.match(r"\s*(\w+):", t); return (c or d)[1], int(e[1]) // 10000 - 4000


def proof(name, seq, defs):                              # the statements that the induction cannot prove any more
    d = f"{OUT}/{name}"; open(d + "/cim_seq_p.sv", "w").write(seq)
    b = subprocess.run(["bash", "-c", f'source "{F}/seq_model.sh"; SEQ="{d}/cim_seq_p.sv" model "{d}/proof" seq_formal "-D INV {" ".join("-D " + x for x in defs)}"'], capture_output=True, text=True); assert b.returncode == 0, b.stdout + b.stderr
    log = subprocess.run([sys.executable, "-I", f"{F}/seq_induct.py", f"{d}/proof/model.smt2", "seq_formal", "bitwuzla", "4", "600"], capture_output=True, text=True).stdout; open(d + "/proof.log", "w").write(log)
    step = log.split(" step:")[1]; return sorted({x.split("#")[0] for x in re.findall(r"^    (\S+) sat", step, re.M)}), log.strip().endswith("PASS")


good = open(f"{R}/rtl/cim_seq.sv").read(); ok = True
exe = sim("unchanged", good, ["INV"]); a = run(exe, "+N=200"); b = run(exe, "+N=40", "+WRITE"); base = re.findall(r"^setting .*", run(exe, "+COUNTS"), re.M); ok &= "200 random runs: no assertion failed" in a and "40 random runs: no assertion failed" in b and len(base) == 84
print(f"unchanged design, every statement in every cycle: 200 random runs, 40 more while the CPU writes, {len(base)} settings:", "no alarm" if ok else "ALARM")
for n, what, macro, x, y in CHANGES:
    assert not x or good.count(x) == 1, (n, good.count(x)); text = good.replace(x, y) if x else good; defs = [macro] if macro else []
    f = failed(run(sim(f"change{n}", text, defs), "+N=200")); open_, passed = proof(f"change{n}", text, defs); 
    ok &= f is not None and not passed and bool(open_)
    print(f"change {n}, {what}: " + (f"CAUGHT in simulation by {f[0]} in cycle {f[1]}" if f else "NOT CAUGHT in simulation") + f"; proof: {'FAILS as it must' if not passed else 'PASSES'}, open: {', '.join(open_)}", flush=True)
    if x:
        t = re.findall(r"^setting .*", run(sim(f"change{n}_unchecked", text, [], check="--no-assert"), "+COUNTS"), re.M); d = [(int(p.split()[-1]), int(q.split()[-1])) for p, q in zip(base, t) if p != q]
        print(f"    without the checks: {len(d)} of {len(t)} totals change" + (f"; the network alone takes {t[0].split()[-1]} for {base[0].split()[-1]}" if n == 5 else " (no window of these runs is silent)" if n == 9 else ""), flush=True)
pair = sim("pair", good, ["INV"], "tb_seq_pair"); log = run(pair, "+N=40"); g = re.search(r"(\d+) rounds, (\d+) common runs to their end: no assertion failed", log); silent = run(pair, "+N=10", "+SILENT"); ok &= g is not None and int(g[2]) > 0 and "no assertion failed" in silent
print(f"Theorem 3 in simulation, unchanged design: {g[0] if g else 'ALARM'}; with one copy silent: {'no alarm' if 'no assertion failed' in silent else 'ALARM'}")
f = failed(run(sim("pair9", good.replace(CHANGES[8][3], CHANGES[8][4]), [], "tb_seq_pair"), "+N=10", "+SILENT")); ok &= f is not None
print("change 9 against Theorem 3, one copy silent: " + (f"CAUGHT by {f[0]}" if f else "NOT CAUGHT")); print("PASS" if ok else "FAIL"); sys.exit(not ok)

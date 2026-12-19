#!/usr/bin/env python3
"""Exploratory, after W4 of docs/SWEEP_GATES.md (not a gate): change one number of the port-level contract the way a broken variant changes the RTL.
Does the changed contract give that variant's cycle counts? Variants (a) to (e) are those of sim/run_sweep_mutants.py; (g) is two idle cycles after every
dense vector, added because W4 did not catch (b), one idle cycle.
  python3 sim/sweep_variant_contract.py <worlds dir> <out dir> build    builds and runs (g) on data set 1 (9 minutes) into <out dir>/g
  python3 sim/sweep_variant_contract.py <worlds dir> <out dir>          compares <out dir>/<letter>/*.cyc with the changed contract"""
import glob, os, subprocess, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, R + "/model")
import gseq_sweep as sw

ADV = "  assign g_adv  = g_on && (g_vec || !occ[g_bank]);\n"
TWO = ("  logic [1:0] mut_idle;\n  always_ff @(posedge clk_i or negedge rst_ni) if (!rst_ni) mut_idle <= '0; else if (g_adv && g_lastw && o_dense) mut_idle <= 2'd2; "
       "else if (mut_idle != '0) mut_idle <= mut_idle - 2'd1;\n  assign g_adv  = g_on && (mut_idle == '0) && (g_vec || !occ[g_bank]);\n")
VARIANT = dict(a=dict(idle_general=1), b=dict(idle_dense=1), c=dict(reuse=12), d=dict(go=sw.K_GO + 1), e=dict(end=sw.K_END + 1), g=dict(idle_dense=2))


def contract(prog, idle_general=0, idle_dense=0, reuse=sw.K_REUSE, go=sw.K_GO, end=sw.K_END):
    """gseq_sweep.contract_cycles with its numbers as arguments, and idle cycles after every vector."""
    first_w, ends = sw.K_FIRST, []
    for s in prog:
        P, words, C = sw.timing([s])[0]; idle = idle_general if s["kind"] == "general" else idle_dense
        w, g = first_w, []
        for k in range(P * C * len(words)):
            if k: w += idle
            if k >= 2: w = max(w, g[k - 2] + reuse)
            w += words[k % len(words)]
            g.append(max(w - 1 + go, g[-1] + sw.K_ENGINE if g else 0))
        ends.append(g[-1] + end); first_w = g[-1] + sw.K_NEXT + end - sw.K_END
    return ends


def main():
    worlds, out = sys.argv[1:3]
    if sys.argv[3:] == ["build"]:
        good = open(R + "/rtl/cim_gseq.sv").read(); assert good.count(ADV) == 1
        os.makedirs(out + "/g", exist_ok=True); open(out + "/g/cim_gseq.sv", "w").write(good.replace(ADV, TWO))
        subprocess.run([R + "/sim/run_gseq_x.sh", out + "/g", *sorted(glob.glob(worlds + "/*_1"))], check=True,
                       env=dict(os.environ, DUT=f"{out}/g/cim_gseq.sv {R}/tb/indep/gseq_x_ref.sv"))
    single, multi = sw.cases()
    parts = dict(general=[p for p in single if p[0]["kind"] == "general"], programs=multi, **{f"dense{k}": [p for p in single if p[0].get("code") == k] for k in range(4)})
    rule = {n: [[int(v) for v in sw.rule_cycles(sw.timing(p))] for p in ps] for n, ps in parts.items()}
    assert all(contract(p) == r for n, ps in parts.items() for p, r in zip(ps, rule[n]))
    for key, change in VARIANT.items():
        runs = moved = bad = miss = said = 0
        for n, ps in parts.items():
            want = [contract(p, **change) for p in ps]; f = f"{out}/{key}/{n}_1.cyc"
            said += sum(x != y for a, b in zip(want, rule[n]) for x, y in zip(a, b))
            moved += len(sw.check(rule[n], f)[2]); g, m, b = sw.check(want, f); runs += g; miss += m; bad += len(b)
        print(f"({key}) {change}: RTL moved {moved} of {runs} counts, the changed contract says {said}; RTL differs from the changed contract in {bad}, {miss} missing", flush=True)


if __name__ == "__main__": main()

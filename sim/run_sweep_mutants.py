#!/usr/bin/env python3
"""W4 of docs/SWEEP_GATES.md: six broken variants of rtl/cim_gseq.sv, each must be caught by the sweep's first data set.
(a) one idle cycle after every vector of the general mode, (b) the same in the dense mode, (c) a bank is refilled only 12 cycles after its pass started,
(d) a pass starts one cycle late, (e) a layer ends one cycle late: caught if a cycle count differs from the prediction (W2 or W3).
(f) taps restart at every row tile: caught if an output byte is wrong (W1).
  python3 sim/run_sweep_mutants.py <worlds dir> <out dir> [letters]        (worlds: model/gseq_sweep.py sweep; after the sweep itself)"""
import glob, os, re, subprocess, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, R + "/model")
import gseq_sweep as sw

ADV = "  assign g_adv  = g_on && (g_vec || !occ[g_bank]);\n"
def idle(mode):
    return ("  logic mut_idle;\n  always_ff @(posedge clk_i or negedge rst_ni) if (!rst_ni) mut_idle <= 1'b0; else mut_idle <= g_adv && g_lastw && " + mode + ";\n"
            "  assign g_adv  = g_on && !mut_idle && (g_vec || !occ[g_bank]);\n")
GO = "  assign pass_go = i_on && full[i_bank] && eng_ready_i;\n"
END = "  assign op_done = ((is_conv || is_fc) && conv_end) || ((o_type == OP_ADD) && add_end) || ((o_type == OP_POOL) && p_done);\n"
MUT = [("a", "one idle cycle after every vector, general mode", "cycles", ADV, idle("o_gc")),
       ("b", "one idle cycle after every vector, dense mode", "cycles", ADV, idle("o_dense")),
       ("c", "a bank refilled only 12 cycles after its pass started", "cycles", ADV,      # unbroken: the first write into the bank at go + 3 at the earliest
        "  logic [3:0] mut_h [2];\n  always_ff @(posedge clk_i or negedge rst_ni)\n    if (!rst_ni) begin mut_h[0] <= '0; mut_h[1] <= '0; end\n"
        "    else for (int b = 0; b < 2; b++) if (op_go) mut_h[b] <= '0; else if (pass_go && (i_bank == 1'(b))) mut_h[b] <= 4'd9; else if (mut_h[b] != '0) mut_h[b] <= mut_h[b] - 4'd1;\n"
        "  assign g_adv  = g_on && (g_vec || (!occ[g_bank] && (mut_h[g_bank] == '0)));\n"),
       ("d", "a pass starts one cycle late", "cycles", GO,
        "  logic [1:0] mut_f;\n  always_ff @(posedge clk_i or negedge rst_ni) if (!rst_ni) mut_f <= '0; else mut_f <= op_go ? 2'b00 : full;\n"
        "  assign pass_go = i_on && full[i_bank] && mut_f[i_bank] && eng_ready_i;\n"),
       ("e", "a layer ends one cycle late", "cycles", END,
        "  logic mut_e;\n  always_ff @(posedge clk_i or negedge rst_ni) if (!rst_ni) mut_e <= 1'b0; else mut_e <= (is_conv || is_fc) && conv_end && !op_go;\n"
        "  assign op_done = mut_e || ((o_type == OP_ADD) && add_end) || ((o_type == OP_POOL) && p_done);\n"),
       ("f", "taps restart at every row tile", "bytes",
        "        end else begin                                        // the next tap, in this row tile or the next\n",
        "        end else if (gc_lastw) begin fx <= '0; atap <= '0; arow <= '0; t <= t + 6'd1; end\n"
        "        else begin                                        // the next tap, in this row tile or the next\n")]


def main():
    worlds, out, only = sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "abcdef"
    good = open(R + "/rtl/cim_gseq.sv").read()
    single, multi = sw.cases()
    parts = dict(general=[p for p in single if p[0]["kind"] == "general"], programs=multi, **{f"dense{k}": [p for p in single if p[0].get("code") == k] for k in range(4)})
    ok = True
    for key, name, how, a, b in MUT:
        if key not in only: continue
        assert good.count(a) == 1, (name, good.count(a))
        d = f"{out}/{key}"; os.makedirs(d, exist_ok=True)
        open(d + "/cim_gseq.sv", "w").write(good.replace(a, b))
        subprocess.run([R + "/sim/run_gseq_x.sh", d, *sorted(glob.glob(worlds + "/*_1"))], check=True, capture_output=True, text=True,
                       env=dict(os.environ, DUT=f"{d}/cim_gseq.sv {R}/tb/indep/gseq_x_ref.sv"))
        tot = diff = wrong = runs = 0; by = []
        for n, progs in parts.items():
            want = [[int(v) for v in sw.rule_cycles(sw.timing(p))] for p in progs]
            g, miss, bad = sw.check(want, f"{d}/{n}_1.cyc"); runs += g; diff += len(bad)
            m = re.search(r"(\d+) programs, \d+ bytes compared: \d+ wrong in (\d+) programs; (\d+) hung", open(f"{d}/{n}_1.log").read())
            tot += int(m[1]); wrong += int(m[2])
            by.append(f"{n} {len(bad)}/{g}" + (f" ({miss} missing)" if miss else ""))
        caught = diff > 0 if how == "cycles" else wrong > 0; ok &= caught
        print(f"({key}) {name}: {'caught' if caught else 'NOT caught'} by {how}; cycle count differs in {diff} of {runs} runs [{'; '.join(by)}]; wrong outputs in {wrong} of {tot} programs", flush=True)
    print("W4 PASS" if ok else "W4 FAIL")


if __name__ == "__main__": main()

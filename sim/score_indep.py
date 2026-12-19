#!/usr/bin/env python3
"""Scores an independent gseq_x.sv (docs/INDEP_GATES.md). Never give this file, the sealed set or the output of "cycles" to the implementer before the end.
  python3 sim/score_indep.py <gseq_x.sv> <sealed dir> <score dir> outputs            J1. Its text may be sent to the implementer: no cycle count in it
  python3 sim/score_indep.py <gseq_x.sv> <sealed dir> <score dir> cycles             J2, and the contract in every cycle (reported). Only once, only after J1 passed on the same file
  python3 sim/score_indep.py <gseq_x.sv> <sealed dir> <score dir> sweep <worlds>     J3, only after "cycles"
Sealed dir: python3 model/gseq_sweep.py nets <sealed dir>. Every version gets its own folder <score dir>/<first 12 digits of its SHA-256>."""
import glob, hashlib, json, os, re, subprocess, sys, time
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, R + "/model")
NETS = ["cnn_s", "dnn_s", "ad"]                                      # 20 inputs each, 5 + 4 + 10 layers
LOG = re.compile(r"(\d+) programs, (\d+) bytes compared: (\d+) wrong in (\d+) programs; (\d+) hung, (\d+) runs without exactly one done, (\d+) starts while the engine was not ready, (\d+) rewrite hazards")


def simulate(dut, out, worlds, extra=()):
    r = subprocess.run([R + "/sim/run_gseq_x.sh", out, *worlds], capture_output=True, text=True, env=dict(os.environ, DUT=" ".join([dut, *extra])))
    if r.returncode: sys.exit("build or run failed:\n" + r.stdout[-3000:] + r.stderr[-1000:])


def outputs_right(out, names, show):
    ok = True
    for i, n in enumerate(names):
        t = open(f"{out}/{n}.log").read(); v = [int(x) for x in LOG.search(t).groups()]; ok &= sum(v[2:]) == 0
        if show:
            print(f"set {i + 1}: {v[0]} programs, {v[1]} bytes compared, {v[2]} wrong in {v[3]} programs; {v[4]} hung, {v[5]} without exactly one done, {v[6]} passes started early, {v[7]} input rows overwritten while read")
            for l in re.findall(r"^case (\d+) \((\d+) layers\): (\d+) bytes wrong", t, re.M): print(f"  set {i + 1}, program {l[0]}: {l[2]} bytes wrong")
    return ok


def main():
    dut, sealed, score, what = os.path.realpath(sys.argv[1]), os.path.realpath(sys.argv[2]), os.path.realpath(sys.argv[3]), sys.argv[4]
    sha = hashlib.sha256(open(dut, "rb").read()).hexdigest(); d = f"{score}/{sha[:12]}"; os.makedirs(d, exist_ok=True)
    stamp = lambda f, o: json.dump(dict(o, sha256=sha, time=time.strftime("%Y-%m-%d %H:%M:%S")), open(f, "w"), indent=1)
    if what == "outputs":
        simulate(dut, d + "/outputs", [f"{sealed}/{n}" for n in NETS]); ok = outputs_right(d + "/outputs", NETS, True)
        stamp(d + "/J1.json", dict(passed=ok)); print(f"version {sha[:12]}: outputs", "all right" if ok else "NOT all right"); return
    if what == "cycles":
        if not (os.path.exists(d + "/J1.json") and json.load(open(d + "/J1.json"))["passed"]): sys.exit("refused: J1 has not passed on this version")
        if glob.glob(score + "/*/J2.json"): sys.exit("refused: the cycles have been judged already, on " + glob.glob(score + "/*/J2.json")[0])
        simulate(dut, d + "/cycles", [f"{sealed}/{n}" for n in NETS], [R + "/formal/contract.sv", R + "/tb/indep/contract_monitor.sv"]); assert outputs_right(d + "/cycles", NETS, False)
        layers = []; total = bad = 0
        for n in NETS:
            want = json.load(open(f"{sealed}/{n}_cycles.json")); got = {}
            for l in open(f"{d}/cycles/{n}.cyc"): c, k, v = map(int, l.split()); got.setdefault(k, set()).add(v)
            assert sorted(got) == list(range(1, len(want) + 1))
            for k, w in enumerate(want, 1):
                seen = sorted(got[k]); before = sorted(got[k - 1]) if k > 1 else [0]
                mine = seen[0] - before[0]; theirs = w - (want[k - 2] if k > 1 else 0); same = len(seen) == 1 and len(before) == 1 and mine == theirs
                layers.append(dict(net=n, layer=k, predicted=theirs, measured=mine, same_for_all_inputs=len(seen) == 1, equal=same)); total += 1; bad += not same
                print(f"{n} layer {k}: predicted {theirs}, measured {mine}" + ("" if len(seen) == 1 else f" (end of layer varies with the input: {seen})") + ("" if same else "   DIFFERENT"))
            print(f"{n}: run of all layers predicted {want[-1]}, measured {sorted(got[len(want)])}; " + re.search(r"contract: .*", open(f"{d}/cycles/{n}.log").read())[0])
        stamp(d + "/J2.json", dict(passed=bad == 0, layers=layers)); print(f"J2 {'PASS' if bad == 0 else 'FAIL'}: {total - bad} of {total} layers equal"); return
    if what == "sweep":
        if not glob.glob(d + "/J2.json"): sys.exit("refused: the cycles of this version have not been judged")
        import gseq_sweep as sw
        worlds = sorted(glob.glob(sys.argv[5] + "/*_[12]")); names = [os.path.basename(w) for w in worlds]; assert len(worlds) == 12
        simulate(dut, d + "/sweep", worlds); right = outputs_right(d + "/sweep", names, True); single, multi = sw.cases(); runs = diff = miss = 0
        parts = dict(general=[p for p in single if p[0]["kind"] == "general"], programs=multi, **{f"dense{k}": [p for p in single if p[0].get("code") == k] for k in range(4)})
        for n in names:
            g, m, b = sw.check([[int(v) for v in sw.rule_cycles(sw.timing(p))] for p in parts[n.rsplit("_", 1)[0]]], f"{d}/sweep/{n}.cyc"); runs += g; miss += m; diff += len(b)
            print(f"{n}: {g} runs, {m} missing, {len(b)} differ", b[:5])
        ok = right and miss == 0 and diff == 0; stamp(d + "/J3.json", dict(passed=ok, runs=runs, missing=miss, differ=diff)); print("J3", "PASS" if ok else "FAIL"); return
    sys.exit(__doc__)


if __name__ == "__main__": main()

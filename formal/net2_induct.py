#!/usr/bin/env python3
"""One-step induction for docs/FORMAL_NET2_PLAN.md:  python3 -I formal/net2_induct.py <model.smt2> <top> <solver> [processes] [seconds]
<solver> may be two, "yices,z3": the first for the statements of count_all.sv (Theorem 2), the second for the others (Theorem 1).
Every assertion of the model is checked twice: base (the reset state and the one after it) and step (it holds in the next state).
  - a statement of count_all.sv is proved from its own short list of facts, formal/net2_lists.json, plus a3_busy when the RTL is there (busy_o of the RTL is the contract's);
    a name with ' at its end is a fact of the next state itself, and the script checks that these uses form no circle
  - every other statement is proved from all assertions of its own files, those of count_all.sv left out
A list is only a hint: too short a list can make a proof fail, never make a false one pass. The solver talk is that of formal/induct_core.py, unchanged."""
import json, os, re, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from induct_core import Model, many


def labels(names):
    """Name in the model -> label in the source: statements in a loop have no name in the model, their label is the comment beside them."""
    src = open(os.path.join(HERE, "count_all.sv")).read().split("\n"); out = {}
    for k in names:
        g = re.match(r"count_all\.sv:(\d+)\.\d+-.*#(\d+)$", k)
        if g: out[k] = re.search(r"/\* (\w+) \*/", src[int(g[1]) - 1])[1] + "#" + g[2]
        elif k.startswith("chk."): out[k] = k[4:].split("#")[0]
    return out


def main():
    m = Model(sys.argv[1], sys.argv[2]); first, last = (sys.argv[3].split(",") * 2)[:2]; procs = int(sys.argv[4]) if len(sys.argv) > 4 else 4; limit = float(sys.argv[5]) if len(sys.argv) > 5 else 900
    lab = labels(m.name); index = {l: m.index[k] for k, l in lab.items()}; assert len(index) == len(lab)
    nice = [lab.get(k, k) for k in m.name]; ok = True; steps = 0

    def check(solver, what, head, goals):
        nonlocal ok; t0 = time.time(); res = many(solver, head, goals, procs, limit); bad = [r for r in res if not r[1].startswith("unsat")]; slow = max(res, key=lambda r: r[2])
        print(f"{solver} {what}: {len(res)} checks, {len(res) - len(bad)} proved, {len(bad)} not; slowest {slow[2]:.1f} s ({nice[slow[0] % m.n]}); {time.time() - t0:.0f} s in all", flush=True)
        for r in bad[:20]: print("   ", nice[r[0] % m.n], r[1][:60].replace("\n", " "), f"{r[2]:.0f} s")
        ok &= not bad and len(res) == len(goals); return len(res)

    counts = [i for i in range(m.n) if m.name[i] in lab]; others = [i for i in range(m.n) if m.name[i] not in lab]
    for solver, group in ((first, counts), (last, others)):
        if group: check(solver, "base", m.head(False), [(i + m.n * s, f"(assert (not {m.a(i, f's{s}')}))\n(check-sat)") for i in group for s in (0, 1)])
    if counts:
        lists = json.load(open(os.path.join(HERE, "net2_lists.json"))); assert set(lists) == set(index), "a statement without a list, or a list without a statement"
        same = {k: {x[:-1] for x in c if x.endswith("'")} for k, c in lists.items()}; order = set()
        while new := {k for k in same if k not in order and same[k] <= order}: order |= new
        assert len(order) == len(same), "facts of the same state used in a circle"
        link = "".join(f"(assert {m.a(i, 's0')})\n" for i in others if re.match(r"a3_busy#", m.name[i]))
        fact = lambda x: m.a(index[x.rstrip("'")], "s1" if x.endswith("'") else "s0")
        steps += check(first, "step, each from its list", m.head(True), [(index[l], link + "\n".join(f"(assert {fact(x)})" for x in c) + f"\n(assert (not {m.a(index[l], 's1')}))\n(check-sat)") for l, c in lists.items()])
    if others:
        own = [i for i in others if not m.name[i].startswith("t_rtl")]                 # t_rtl_*: the RTL's ports against the checker's, used by no other statement
        steps += check(last, f"step, from the {len(own)} assertions beside count_all.sv", m.head(True) + "\n".join(f"(assert {m.a(i, 's0')})" for i in own) + "\n", [(i, f"(assert (not {m.a(i, 's1')}))\n(check-sat)") for i in others])
    print(f"{m.n} assertions in the model, {steps} steps checked;", "PASS" if ok and steps == m.n else "FAIL"); sys.exit(not (ok and steps == m.n))


if __name__ == "__main__": main()

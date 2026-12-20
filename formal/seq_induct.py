#!/usr/bin/env python3
"""One-step induction for docs/FORMAL_SEQ_PLAN.md:  python3 -I formal/seq_induct.py <model.smt2> <top> <solver> [processes] [seconds]
Every assertion of the model is checked twice: base (the reset state and the one after it) and step (from a state where all assertions hold, it holds in the next state).
No assertion is assumed without being proved itself. The solver talk is that of formal/induct_core.py, unchanged."""
import os, re, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from induct_core import Model, many


def labels(m):
    """A statement's label in the source; for statements in a loop, the comment beside them and a number."""
    src = {}; out = []
    for k in m.name:
        g = re.match(r"([\w.]+\.sv):(\d+)\.\d+-.*#(\d+)$", k)
        if not g: out.append(k.split("#")[0] if "#1" in k else k); continue
        if g[1] not in src: src[g[1]] = open(os.path.join(HERE, g[1])).read().split("\n")
        t = src[g[1]][int(g[2]) - 1]; c = re.search(r"/\* (\w+) \*/", t); d = re.match(r"\s*(\w+):", t); out.append(f"{c[1]}#{g[3]}" if c else d[1] if d else f"{g[1]}:{g[2]}")
    return out


def main():
    m = Model(sys.argv[1], sys.argv[2]); solver = sys.argv[3]; procs = int(sys.argv[4]) if len(sys.argv) > 4 else 4; limit = float(sys.argv[5]) if len(sys.argv) > 5 else 900
    nice = labels(m); ok = True

    def check(what, head, goals):
        nonlocal ok; t0 = time.time(); res = many(solver, head, goals, procs, limit); bad = [r for r in res if not r[1].startswith("unsat")]; slow = max(res, key=lambda r: r[2])
        print(f"{solver} {what}: {len(res)} checks, {len(res) - len(bad)} proved, {len(bad)} not; slowest {slow[2]:.1f} s ({nice[slow[0] % m.n]}); {time.time() - t0:.0f} s in all", flush=True)
        for r in bad[:60]: print("   ", nice[r[0] % m.n], r[1][:60].replace("\n", " "), f"{r[2]:.0f} s")
        ok &= not bad and len(res) == len(goals); return len(res)

    check("base", m.head(False), [(i + m.n * s, f"(assert (not {m.a(i, f's{s}')}))\n(check-sat)") for s in (0, 1) for i in range(m.n)])
    steps = check("step", m.head(True) + "\n".join(f"(assert {m.a(i, 's0')})" for i in range(m.n)) + "\n", [(i, f"(assert (not {m.a(i, 's1')}))\n(check-sat)") for i in range(m.n)])
    print(f"{m.n} assertions in the model, {steps} steps checked;", "PASS" if ok and steps == m.n else "FAIL"); sys.exit(not (ok and steps == m.n))


if __name__ == "__main__": main()

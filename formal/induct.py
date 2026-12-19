#!/usr/bin/env python3
"""F2 of docs/FORMAL_PLAN.md: the proof again with another solver, without yosys-smtbmc, one assertion at a time.
Base: every assertion holds in the first cycle and, from there, in the second. Step: from any state in which ALL assertions hold, assertion i holds in the next cycle.
  python3 formal/induct.py <model.smt2> <solver: yices | z3 | cvc5 | bitwuzla> [processes, default 4] [seconds per assertion, default 600] [only these assertions: 3,17]"""
import os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
BIN = os.environ.get("OSS_CAD", os.path.expanduser("~/tools/oss-cad-suite-20261218/oss-cad-suite")) + "/bin/"
CMD = dict(yices=["yices-smt2", "--incremental"], z3=["z3", "-in", "-smt2"], cvc5=["cvc5", "--incremental", "--lang", "smt2"], bitwuzla=["bitwuzla", "--lang", "smt2"])
M = "gseq_formal"


def head(model, step):
    """One transition s0 -> s1. Step: every assertion assumed in s0. Base: s0 is the initial state."""
    f = lambda n, s: f"(assert (|{M}_{n}| {s}))"
    t = [model, f"(declare-fun s0 () |{M}_s|)", f"(declare-fun s1 () |{M}_s|)", f"(assert (|{M}_h| s0))", f("u", "s0"), f("u", "s1"), f"(assert (|{M}_t| s0 s1))"]
    t += [f("a", "s0"), f"(assert (not (|{M}_is| s0)))", f"(assert (not (|{M}_is| s1)))"] if step else [f("i", "s0"), f"(assert (|{M}_is| s0))", f"(assert (not (|{M}_is| s1)))"]
    return "(set-logic QF_AUFBV)\n" + "\n".join(t) + "\n"


def ask(solver, text, goals, limit):
    """goals: [(name, smt formula to refute)]; one solver process, one push per goal; a goal over the limit ends the process and is reported."""
    res = []; k = 0
    while k < len(goals):
        p = subprocess.Popen([BIN + CMD[solver][0], *CMD[solver][1:]], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        p.stdin.write(text); p.stdin.flush(); dead = False
        while k < len(goals) and not dead:
            n, g = goals[k]; k += 1; t0 = time.time()
            p.stdin.write(f"(push 1)\n(assert {g})\n(check-sat)\n(pop 1)\n"); p.stdin.flush()
            import select
            r = select.select([p.stdout], [], [], limit)[0]
            ans = p.stdout.readline().strip() if r else "timeout"
            res.append((n, ans, time.time() - t0)); dead = ans not in ("sat", "unsat")
        p.kill(); p.wait()
    return res


def main():
    model, solver = open(sys.argv[1]).read(), sys.argv[2]
    procs, limit = int(sys.argv[3]) if len(sys.argv) > 3 else 4, float(sys.argv[4]) if len(sys.argv) > 4 else 600
    where = {int(i): w.strip().split("/")[-1] for i, w in re.findall(r"^; yosys-smt2-assert (\d+) (.*)$", model, re.M)}
    n = len(re.findall(rf"^\(define-fun \|{M}_a \d+\|", model, re.M)); assert sorted(where) == list(range(n))
    only = [int(x) for x in sys.argv[5].split(",")] if len(sys.argv) > 5 else range(n); t0 = time.time(); ok = True
    for name, step, goals in (("base", False, [(f"{i}@{s}", f"(not (|{M}_a {i}| {s}))") for i in only for s in ("s0", "s1")]), ("step", True, [(str(i), f"(not (|{M}_a {i}| s1))") for i in only])):
        text = head(model, step)
        with ThreadPoolExecutor(procs) as ex: res = [x for r in ex.map(lambda k: ask(solver, text, goals[k::procs], limit), range(procs)) for x in r]
        bad = [r for r in res if r[1] != "unsat"]; ok &= not bad and len(res) == len(goals)
        print(f"{solver} {name}: {len(res)} of {len(goals)} checks, {len(res) - len(bad)} proved, {len(bad)} not; slowest {max(r[2] for r in res):.1f} s; {time.time() - t0:.0f} s in all", flush=True)
        for r in bad[:20]: print("   ", r[0], where[int(r[0].split('@')[0])], r[1], f"{r[2]:.0f} s")
        for r in sorted(res, key=lambda r: -r[2])[:3]: print("    slow:", where[int(r[0].split('@')[0])], r[1], f"{r[2]:.1f} s")
    print(f"{n} assertions in the model;", "PASS" if ok else "FAIL")


if __name__ == "__main__": main()

#!/usr/bin/env python3
"""Induction with only the assumptions a statement needs (C2 and C3 of docs/FORMAL_COUNT_PLAN.md).
  python3 formal/induct_core.py cores <model.smt2> <top> <cores.json> [processes] [seconds]             bitwuzla proves every step and says which assertions of the state before it used
  python3 formal/induct_core.py prove <model.smt2> <top> <cores.json> <solver> [processes] [seconds]    another solver proves base and step again, each step from that list only
A name with ' at its end is a fact of the next state itself; the script checks that these uses form no circle.
A list is only a hint: using fewer assumptions can make a proof fail, never make a false one pass. A statement without a list is proved from all assertions of its own source files
(for the model with the RTL: the 1,026 of gseq_formal.sv, as in docs/FORMAL_PLAN.md)."""
import json, os, re, select, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
BIN = os.environ.get("OSS_CAD", os.path.expanduser("~/tools/oss-cad-suite-20261218/oss-cad-suite")) + "/bin/"
CMD = dict(yices=["yices-smt2", "--incremental"], z3=["z3", "-in", "-smt2"], cvc5=["cvc5", "--incremental", "--lang", "smt2"], bitwuzla=["bitwuzla", "--lang", "smt2"])


class Model:
    def __init__(self, path, top):
        self.text, self.M = open(path).read(), top
        found = re.findall(r"^; yosys-smt2-assert (\d+) (?:\$(\d+) )?(.*)$", self.text, re.M); n = len(found)
        assert sorted(int(i) for i, _, _ in found) == list(range(n)) and n == len(re.findall(rf"^\(define-fun \|{top}_a \d+\|", self.text, re.M))
        seen = {}; self.name = [""] * n                  # statements of one loop share a source line: number them in the order in which they were made
        for i, _, w in sorted(found, key=lambda x: (int(x[1] or 0), int(x[0]))):
            w = re.sub(r"^g\.", "", w.strip().split("/")[-1]); seen[w] = seen.get(w, 0) + 1; self.name[int(i)] = f"{w}#{seen[w]}"
        self.n, self.index = n, {k: i for i, k in enumerate(self.name)}

    def f(self, n, s): return f"(assert (|{self.M}_{n}| {s}))"
    def a(self, i, s): return f"(|{self.M}_a {i}| {s})"
    def head(self, step):
        M = self.M
        t = [self.text, f"(declare-fun s0 () |{M}_s|)", f"(declare-fun s1 () |{M}_s|)", f"(assert (|{M}_h| s0))", f"(assert (|{M}_h| s1))", self.f("u", "s0"), self.f("u", "s1"), f"(assert (|{M}_t| s0 s1))"]
        t += [f"(assert (not (|{M}_is| s0)))"] if step else [self.f("i", "s0"), f"(assert (|{M}_is| s0))"]
        return "(set-logic QF_AUFBV)\n" + "\n".join(t + [f"(assert (not (|{M}_is| s1)))"]) + "\n"


def ask(solver, head, goals, limit, opts=""):
    """goals: [(key, lines)]; every goal in its own push; a goal over the limit ends the process."""
    res = []; k = 0
    while k < len(goals):
        p = subprocess.Popen([BIN + CMD[solver][0], *CMD[solver][1:]], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=0)
        p.stdin.write((opts + head).encode()); dead = False; buf = b""
        while k < len(goals) and not dead:
            key, lines = goals[k]; k += 1; t0 = time.time()
            p.stdin.write(("(push 1)\n" + lines + "\n(echo \"done\")\n(pop 1)\n").encode())
            while b"done" not in buf:
                r = select.select([p.stdout], [], [], max(0.0, limit - (time.time() - t0)))[0]
                d = os.read(p.stdout.fileno(), 1 << 16) if r else b""
                if not d: dead = True; break
                buf += d
            ans, _, buf = (buf.partition(b"done") if not dead else (b"timeout", b"", b""))
            buf = buf.lstrip(b'"\n'); res.append((key, ans.decode().strip().strip('"').strip(), time.time() - t0))
        p.kill(); p.wait()
    return res


def many(solver, head, goals, procs, limit, opts=""):
    with ThreadPoolExecutor(procs) as ex: return [x for r in ex.map(lambda j: ask(solver, head, goals[j::procs], limit, opts), range(procs)) for x in r]


def report(what, m, res, t0):
    bad = [r for r in res if not r[1].startswith("unsat")]; slow = max(res, key=lambda r: r[2])
    print(f"{what}: {len(res)} checks, {len(res) - len(bad)} proved, {len(bad)} not; slowest {slow[2]:.1f} s ({m.name[slow[0] % m.n]}); {time.time() - t0:.0f} s in all", flush=True)
    for r in bad[:20]: print("   ", m.name[r[0] % m.n], r[1][:60].replace("\n", " "), f"{r[2]:.0f} s")
    return not bad


def main():
    mode, m, path = sys.argv[1], Model(sys.argv[2], sys.argv[3]), sys.argv[4]; arg = sys.argv[5:]; t0 = time.time()
    if mode == "cores":
        procs, limit = int(arg[0]) if arg else 4, float(arg[1]) if len(arg) > 1 else 900
        lits = "\n".join(f"(declare-const h{i} Bool)\n(assert (=> h{i} {m.a(i, 's0')}))" for i in range(m.n)) + "\n"; every = " ".join(f"h{i}" for i in range(m.n))
        res = many("bitwuzla", m.head(True) + lits, [(i, f"(assert (not {m.a(i, 's1')}))\n(check-sat-assuming ({every}))\n(get-unsat-assumptions)") for i in range(m.n)], procs, limit, "(set-option :produce-unsat-assumptions true)\n")
        ok = report("bitwuzla, step with lists", m, res, t0)
        cores = {m.name[k]: [m.name[int(x)] for x in re.findall(r"\bh(\d+)\b", a)] for k, a, _ in res if a.startswith("unsat")}
        json.dump(cores, open(path, "w"), indent=0); print(f"lists: {len(cores)}, longest {max(map(len, cores.values()))}, mean {sum(map(len, cores.values())) / len(cores):.1f} of {m.n} assertions"); sys.exit(not ok)
    solver, procs, limit = arg[0], int(arg[1]) if len(arg) > 1 else 4, float(arg[2]) if len(arg) > 2 else 900
    cores = json.load(open(path)); src = lambda k: "count" if ("count.sv" in k or k.startswith("chk.")) else "rtl"
    own = [i for i in range(m.n) if src(m.name[i]) == "rtl" and not m.name[i].startswith("t_rtl")]
    ok = report(f"{solver} base", m, many(solver, m.head(False), [(i + m.n * s, f"(assert (not {m.a(i, f's{s}')}))\n(check-sat)") for i in range(m.n) for s in (0, 1)], procs, limit), t0); t0 = time.time()
    same = {k: {x[:-1] for x in c if x.endswith("'")} for k, c in cores.items()}; order = set()
    while new := {k for k in same if k not in order and same[k] <= order}: order |= new
    assert len(order) == len(same), "facts of the same state used in a circle"
    link = [k for k in m.index if re.match(r"a3_busy#", k)]                        # with the RTL: the environment's rules are stated on its busy_o, proved equal to the contract's
    fact = lambda k: m.a(m.index[k.rstrip("'")], "s1" if k.endswith("'") else "s0")
    listed = [i for i in range(m.n) if m.name[i] in cores]; rest = [i for i in range(m.n) if m.name[i] not in cores]
    res = many(solver, m.head(True), [(i, "\n".join(f"(assert {fact(k)})" for k in link + cores[m.name[i]]) + f"\n(assert (not {m.a(i, 's1')}))\n(check-sat)") for i in listed], procs, limit)
    ok &= report(f"{solver} step, from the lists", m, res, t0); n = len(res); t0 = time.time()
    if rest:
        res = many(solver, m.head(True) + "\n".join(f"(assert {m.a(i, 's0')})" for i in own) + "\n", [(i, f"(assert (not {m.a(i, 's1')}))\n(check-sat)") for i in rest], procs, limit); n += len(res)
        ok &= report(f"{solver} step, from the {len(own)} assertions of gseq_formal.sv", m, res, t0)
    print(f"{m.n} assertions in the model, {n} steps checked;", "PASS" if ok and n == m.n else "FAIL"); sys.exit(not (ok and n == m.n))


if __name__ == "__main__": main()

#!/usr/bin/env python3
"""C4 of docs/FORMAL_COUNT_PLAN.md: the compiler's cycle count is the formula, for every legal record of the dense and general modes, none sampled.
  python3 formal/count_formula.py records <file>      writes every legal record (words 0, 6, 7 as hex) with the compiler's passes, words and cycles
  python3 formal/count_formula.py programs            the 10,260 programs of the sweep: 9 + sum of the formula = the frozen prediction
The compiler's number is ad_sched.gseq_cycles itself: its source is run with one added line that also notes the end after every chain, so one run gives every map size."""
import inspect, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "model"))
import numpy as np
import ad_sched, gseq_sweep

FORMULA = lambda n, w: (n - 1) * max(9, w) + w + 37
LINE = "            end = max(end, res_free + RQ_LAT + WB)\n"
src = inspect.getsource(ad_sched.gseq_cycles); assert src.count(LINE) == 1
ns = dict(vars(ad_sched)); exec(src.replace("def gseq_cycles(positions, words, C):", "def noted(positions, words, C, note):").replace(LINE, LINE + "            note.append(end + BAR)\n"), ns)


def ends(words, chains):
    """Compiler's cycles of a later layer (one more for PER_LAYER) after 1, 2, ... chains."""
    note = []; last = ns["noted"](chains, words, 1, note)
    assert len(note) == chains and last == note[-1] == ad_sched.gseq_cycles(chains, words, 1)
    return np.array(note) + ad_sched.PER_LAYER


def records():
    """(w0, w6, w7, passes, words, cycles) of every legal record; other fields zero."""
    out = []; layers = 0
    cls = {(s["mode"], s["taps"], s["R"]): s["words"] for s in gseq_sweep.general_shapes()}
    ow, oh = np.meshgrid(np.arange(1, 65), np.arange(1, 65), indexing="ij"); ow, oh = ow.ravel(), oh.ravel()
    for (mode, taps, R), words in cls.items():
        e = ends(words, 1024)
        for C in (1, 2, 4):
            k = ow * oh * C <= 1024; N = (ow * oh * C)[k]
            f = lambda v: np.full(N.size, v)
            out.append(np.stack([f((R & 15) << 19), f((C << 1) | ((R >> 4) << 23) | (1 << 25)), (ow[k] - 1) | ((oh[k] - 1) << 6) | ((taps - 1) << 12) | (mode << 22), N * R, f(words[0]), e[N - 1]], 1))
    general = sum(len(x) for x in out)
    for R in range(1, 64):
        for code in range(4):
            C = np.arange(1, 64); e = ends([1 << code] * R, 63); f = lambda v: np.full(C.size, v)
            out.append(np.stack([f(((R & 15) << 19) | (code << 4)), (C << 1) | ((R >> 4) << 23) | 1, f(0), C * R, f(1 << code), e[C - 1]], 1))
    a = np.concatenate(out)
    return a, general


if __name__ == "__main__":
    assert (ad_sched.PER_LAYER, ad_sched.FIRST) == (1, 9)
    if sys.argv[1] == "records":
        a, general = records(); n, w, c = a[:, 3], a[:, 4], a[:, 5]
        bad = int((c != (n - 1) * np.maximum(9, w) + w + 37).sum())
        print(f"{len(a)} legal records ({general} convolution, {len(a) - general} dense): compiler's cycles differ from the formula on {bad}; largest {c.max()} cycles, {n.max()} passes")
        with open(sys.argv[2], "w") as f: f.writelines("%08x %08x %08x %05x %02x %010x\n" % tuple(r) for r in a.tolist())
        sys.exit(bad != 0)
    single, multi = gseq_sweep.cases(); bad = runs = 0
    for prog in single + multi:
        t, want = 9, gseq_sweep.rule_cycles(gseq_sweep.timing(prog))
        for (P, words, C), q in zip(gseq_sweep.timing(prog), want): t += FORMULA(P * C * len(words), words[0]); runs += 1; bad += int(t != q)
    print(f"{len(single) + len(multi)} programs, {runs} counts: {bad} differ from the frozen rule"); sys.exit(bad != 0)

#!/usr/bin/env python3
"""Check an MLPerf Tiny runner session on HopCIM against the reference runtime.

Reads the runner's own outputs (sessions/<time>/results.json and results.txt) and compares every result
vector the board reported with the TFLite Micro output for that input (mlperf/reference_kws01.json):
th_results prints floor(1000 (q + 128) / 256) / 1000, which is one-to-one in q, so the int8 output is
recovered exactly. Accuracy mode: also recomputes top-1 as the runner does (argmax of the normalised
vector, first index on ties) and checks the runner's printed "Top 1%". Performance mode: per-window
runtime and throughput, the median, and that every window lasted at least 10 s.

  python3 mlperf/check_session.py <run dir or session dir> [--open]   (writes check.txt next to results.json)
--open: compare with mlperf/reference_open_kws01.json (raw audio in, HopCIM's integer MFCC); top-1 is then
HopCIM's own, checked against that reference's top-1 on the same inputs.
"""
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(HERE, "reference_kws01.json")
REF_OPEN = os.path.join(HERE, "reference_open_kws01.json")


def decode(v):
    t = round(v * 1000)
    k = [k for k in range(256) if k * 1000 // 256 == t]
    assert len(k) == 1, v
    return k[0] - 128


def main():
    where = sys.argv[1]
    is_open = "--open" in sys.argv[2:]
    hits = glob.glob(os.path.join(where, "sessions", "*", "results.json")) or glob.glob(os.path.join(where, "results.json"))
    assert len(hits) == 1, hits
    sdir = os.path.dirname(hits[0])
    res = json.load(open(hits[0]))
    txt = open(os.path.join(sdir, "results.txt")).read()
    ref = {e["file"]: e for e in json.load(open(REF_OPEN if is_open else REF))["inputs"]}
    out = []
    say = lambda s: (print(s), out.append(s))         # noqa: E731
    entries = [r for r in res if "infer" in r and "file" in r]
    mode = entries[0].get("mode")
    exact = 0
    correct = 0
    for r in entries:
        got = [decode(v) for v in r["infer"]["results"]]
        e = ref[r["file"]]
        exact += got == e["softmax"]
        s = sum(r["infer"]["results"])
        norm = [v / s for v in r["infer"]["results"]]
        correct += max(range(12), key=lambda i: (norm[i], -i)) == int(r["class"])
    n = len(entries)
    say(f"session {os.path.relpath(sdir, HERE)}: mode {mode}, {n} result vectors")
    say(f"board output = {'HopCIM golden (integer MFCC) + TFLite Micro' if is_open else 'TFLite Micro'} output "
        f"(int8, exact): {exact} of {n}")
    ok = exact == n
    if mode == "a":
        m = re.search(r"Top 1% = ([\d.]+)", txt)
        say(f"top-1 recomputed from the board's vectors: {correct}/{n} = {100 * correct / n:.2f} %; runner's results.txt: "
            f"Top 1% = {m.group(1) if m else 'missing'}")
        ref_top = sum(ref[r["file"]]["top1"] == int(r["class"]) for r in entries)
        say(f"{'expected' if is_open else 'reference'} top-1 on the same inputs: {ref_top}/{n} = {100 * ref_top / n:.2f} %")
        ok &= m is not None and abs(float(m.group(1)) - 100 * correct / n) < 0.05 and correct == ref_top
    else:
        thr = [r["infer"]["throughput"] for r in entries]
        rt = [r["infer"]["elapsed_time"] / 1e6 for r in entries]
        for i, r in enumerate(entries):
            say(f"window {i + 1}: {r['file']}, {r['infer']['iterations']} inferences ({r['infer']['warmups']} warm-up) in "
                f"{rt[i]:.6f} s = {thr[i]:.3f} inf./s, {1e6 * rt[i] / r['infer']['iterations']:.1f} us each")
        med = sorted(thr)[len(thr) // 2]
        m = re.search(r"Median throughput is\s+([\d.]+)", txt)
        say(f"median throughput {med:.3f} inf./s ({1e3 / med:.3f} ms per inference); runner's results.txt: "
            f"{m.group(1) if m else 'missing'}; every window >= 10 s: {all(t >= 10 for t in rt)}")
        ok &= m is not None and abs(float(m.group(1)) - med) < 0.001 and all(t >= 10 for t in rt) and n == 5
    say("CHECK PASS" if ok else "CHECK FAIL")
    open(os.path.join(sdir, "check.txt"), "w").write("\n".join(out) + "\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

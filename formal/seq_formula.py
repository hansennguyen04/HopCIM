#!/usr/bin/env python3
"""Q4 (counts) and Q5 of docs/FORMAL_SEQ_PLAN.md:  python3 formal/seq_formula.py <output of Vtb_seq_all +COUNTS>
The formulas are written down here a second time, from section 1 of the plan, independently of formal/seq_check.sv."""
import json, os, re, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); up = lambda r: (r + 1) // 2
def engine(n, w, r): return (n - 1) * 9 + w + 22 + up(r)                       # a layer on the CIM engine: n passes, w input words of one vector, r results of the last pass
def unit(n, w, r): return (n - 1) * 9 + w + 9 + up(r)                          # a depthwise layer on the digital unit
def window(f, rows): return 70 + 41 * f + 94 * rows
LAYERS = [engine(500, 10, 16)] + [x for _ in range(4) for x in (unit(1250, 9, 1), engine(500, 10, 16))] + [engine(1, 64, 12)]
def run(wp, only, f, every, stop): return 1 + (window(f, 49 if every else f) if wp else 0) + (0 if wp and only else sum(LAYERS[:stop if 1 <= stop <= 9 else 10]))

seen = {}
for x in re.findall(r"^setting wp (\d) only (\d) frame (\d) all (\d) stop (\d+) cycles (\d+)$", open(sys.argv[1]).read(), re.M): *k, c = map(int, x); assert tuple(k) not in seen; seen[tuple(k)] = c
want = {(0, 0, 0, 0, s) for s in range(16)} | {(1, 1, f, a, 0) for f in (0, 1) for a in (0, 1)} | {(1, 0, f, a, s) for f in (0, 1) for a in (0, 1) for s in range(16)}
bad = [(k, c, run(*k)) for k, c in seen.items() if c != run(*k)]; q4 = set(seen) == want and len(want) == 84 and not bad
print(f"Q4: {len(seen)} settings simulated, {len(seen) - len(bad)} equal to the formulas; network alone {seen[0, 0, 0, 0, 0]}, longest run {max(seen.values())} cycles:", "PASS" if q4 else f"FAIL {bad[:5]}")
p = json.load(open(f"{R}/model/dwu_prediction.json"))["D4"]; mine = [LAYERS[0] + 2] + LAYERS[1:]        # its first layer includes the start cycle and the interrupt register
q5 = p["segments"] == mine and p["cycles"] == sum(mine)
print(f"Q5: formulas {LAYERS}, sum {sum(LAYERS)}; frozen prediction {p['segments']}, total {p['cycles']} (2 more: start and interrupt):", "PASS" if q5 else "FAIL"); sys.exit(not (q4 and q5))

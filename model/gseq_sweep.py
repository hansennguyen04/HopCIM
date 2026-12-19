#!/usr/bin/env python3
"""Every layer shape a cim_gseq record can encode in the dense and general convolution modes, with the frozen rule's cycles (docs/SWEEP_GATES.md),
and the test vectors for tb/indep/tb_gseq_x.sv (that gate and docs/INDEP_GATES.md).
  gseq_sweep.py predict              enumerate, predict, compare with the port-level contract of docs/SEQ_SPEC.md -> model/sweep_prediction.json
  gseq_sweep.py nets <dir>           worlds of the three networks already run in RTL (CNN-S, DNN-S, anomaly detection on random inputs)
  gseq_sweep.py sweep <dir>          worlds of the sweep (only after the gate is frozen)
  gseq_sweep.py practice <dir>       a few random shapes with expected outputs and no cycle counts, for the independent implementer
  gseq_sweep.py check <dir>          cycles the bench wrote to <dir>/*.cyc against the prediction
The rule is not defined here: ad_sched.gseq_cycles (frozen cfd1a4b) with +1 per layer and +9 for a run's first (rule net5, frozen 564b986)."""
import hashlib, json, os, sys
import numpy as np
import ad_sched
import gseq_program_model as pm

HERE = os.path.dirname(os.path.abspath(__file__))
TILES, ENTRIES, WORDS, TMAX, RMAX, CMAX = 512, 2048, 2048, 64, 63, 63
SEED = 20261219
# port-level contract (docs/SEQ_SPEC.md section 6): cycles between events at the module's ports
K_FIRST, K_NEXT, K_REUSE, K_GO, K_ENGINE, K_END = 14, 37, 3, 1, 9, 32


def nt_words(mode):
    return (64, 1) if mode == 0 else ((8, 4, 2, 1)[mode - 1], (1, 2, 4, 8)[mode - 1])      # taps per row tile, words per tap


def general_shapes():
    out = []
    for mode in range(5):
        nt, w = nt_words(mode)
        for taps in range(1, TMAX + 1):
            R = -(-taps // nt)
            if R <= RMAX:
                out += [dict(kind="general", mode=mode, taps=taps, R=R, C=C, words=[min(nt, taps - nt * r) * w for r in range(R)]) for C in (1, 2, 4)]
    return out


def dense_shapes():
    return [dict(kind="dense", code=code, R=R, C=C, words=[(1, 2, 4, 8)[code]] * R)
            for R in range(1, RMAX + 1) for C in range(1, CMAX + 1) if R * C <= TILES for code in range(4)]


def largest_map(s, rng):
    """A kernel of s's taps (height x width, width <= 16) and the largest VALID output map, strides 1, that the source and destination banks hold."""
    bpp = 1 if s["mode"] == 0 else 8 * nt_words(s["mode"])[1]
    best = None
    for kw in rng.permutation([k for k in range(1, 17) if s["taps"] % k == 0]):
        kh = s["taps"] // int(kw)
        for ow in range(1, 65):
            W = ow + int(kw) - 1
            oh = min(64, 1024 // ow, WORDS // (2 * s["C"] * ow), WORDS * 8 // (W * bpp) - kh + 1)
            if oh >= 1 and (best is None or oh * ow > best["oh"] * best["ow"]):
                best = dict(kh=kh, kw=int(kw), ow=ow, oh=oh, bpp=bpp)
    return best


def geometry(s, P, big, rng):
    """P positions (as a row, a column or the largest map) with strides 1 to 3 where they fit."""
    if P == "max":
        g, ow, oh, sx, sy = dict(big), big["ow"], big["oh"], 1, 1
    else:
        g = dict(big); ow, oh = (P, 1) if rng.integers(2) else (1, P)
        sx, sy = int(rng.integers(1, 4)), int(rng.integers(1, 4))
    while True:
        W = (ow - 1) * sx + g["kw"]; H = (oh - 1) * sy + g["kh"]
        if H * W * g["bpp"] <= WORDS * 8: break
        if sx == sy == 1: return None
        sx = sy = 1
    g.update(ow=ow, oh=oh, SX=sx * g["bpp"], SY=sy * W * g["bpp"], FY=W * g["bpp"])
    return g


def contract_cycles(layers):
    """Start to busy low of a run, from the port-level contract alone. layers: [(positions, words, C)]. Another route than the rule's."""
    first_w, ends = K_FIRST, []
    for P, words, C in layers:
        w, go = first_w, []                                  # w: cycle of the next engine write
        for k in range(P * C * len(words)):
            if k >= 2: w = max(w, go[k - 2] + K_REUSE)
            w += words[k % len(words)]                       # one write per cycle; w is now one past the vector's last write
            go.append(max(w - 1 + K_GO, go[-1] + K_ENGINE if go else 0))
        ends.append(go[-1] + K_END)
        first_w = go[-1] + K_NEXT
    return ends


def rule_cycles(layers):
    c = [ad_sched.gseq_cycles(P, w, C) + ad_sched.PER_LAYER + (ad_sched.FIRST if i == 0 else 0) for i, (P, w, C) in enumerate(layers)]
    return list(np.cumsum(c))


def cases():
    """Every general shape at 1, 2, 3 positions and at its largest map; every dense shape; 400 random programs of 2 to 15 layers."""
    rng = np.random.default_rng(SEED)
    single, general = [], general_shapes()
    for s in general:
        big = largest_map(s, rng)
        for P in (1, 2, 3, "max"):
            g = geometry(s, P, big, rng)
            if g and not (P != "max" and P * 2 * s["C"] > WORDS): single.append([dict(s, **g)])
    single += [[s] for s in dense_shapes()]
    multi, dense = [], dense_shapes()
    for _ in range(400):
        prog = []
        for _ in range(int(rng.integers(2, 16))):
            if rng.integers(2):
                s = general[rng.integers(len(general))]
                prog.append(dict(s, **geometry(s, int(rng.integers(1, 4)), largest_map(s, rng), rng)))
            else: prog.append(dict(dense[rng.integers(len(dense))]))
        multi.append(prog)
    for prog in single + multi:                              # fields that must not change the timing: banks, bases, zero points, activation
        src = int(rng.integers(3))
        for s in prog:
            dst = (src + int(rng.integers(1, 3))) % 3
            s.update(src=src, dst=dst, tbase=int(rng.integers(0, TILES - s["R"] * s["C"] + 1)), pbase=16 * int(rng.integers(0, 128 - s["C"] + 1)),
                     zin=int(rng.integers(-128, 128)), zout=int(rng.integers(-128, 128)), relu=int(rng.integers(2)))
            src = dst
    return single, multi


def positions(s): return s["ow"] * s["oh"] if s["kind"] == "general" else 1
def timing(prog): return [(positions(s), s["words"], s["C"]) for s in prog]


def record(s):
    w0 = (s["src"] << 8) | (s["dst"] << 10) | (s["relu"] << 12) | ((s["R"] & 15) << 19)
    w1 = ((s["zin"] & 255) << 8) | ((s["zout"] & 255) << 16)
    w6 = (s["C"] << 1) | (s["tbase"] << 7) | ((s["pbase"] // 16) << 16) | ((s["R"] >> 4) << 23)
    if s["kind"] == "dense": return [w0 | (s["code"] << 4), w1, 0, 0, 0, 0, w6 | 1, 0]
    return [w0 | ((16 * s["C"] - 1) << 13), w1, s["SX"], s["SY"], s["FY"], 0, w6 | (1 << 25),
            (s["ow"] - 1) | ((s["oh"] - 1) << 6) | ((s["taps"] - 1) << 12) | ((s["kw"] - 1) << 18) | (s["mode"] << 22)]


def write_hex(path, a): open(path, "w").write("\n".join("%08x" % (int(v) & 0xFFFFFFFF) for v in a) + "\n")


def write_world(d, tiles, prm, images, progs):
    """progs: [(records, image index, expected ACT bytes per layer, {tile: rows kept})]. Files as tb/indep/tb_gseq_x.sv reads them; no cycle count
    in any of them. Rows a row tile does not write must have zero weights (docs/SEQ_SPEC.md): the bench clears them for the program's run."""
    os.makedirs(d, exist_ok=True)
    write_hex(f"{d}/tiles.hex", np.frombuffer(tiles.astype(np.int8).tobytes(), "<u4"))
    write_hex(f"{d}/params.hex", prm.reshape(-1))
    write_hex(f"{d}/act.hex", np.frombuffer(np.stack(images).astype(np.int8).tobytes(), "<u4"))
    desc, table, exp, mask, off = [], [], [], [], 0
    for recs, img, outs, keep in progs:
        table += [len(recs), len(desc) // 8, img, off, len(mask), len(keep)]
        mask += [(t << 8) | n for t, n in sorted(keep.items())]
        for r in recs: desc += r
        for o in outs: exp.append(o.astype(np.int8)); off += len(o) // 4
    write_hex(f"{d}/desc.hex", desc); write_hex(f"{d}/cases.hex", table)
    write_hex(f"{d}/exp.hex", np.frombuffer(np.concatenate(exp).tobytes(), "<u4"))
    write_hex(f"{d}/mask.hex", mask or [0])
    write_hex(f"{d}/size.hex", [len(tiles), len(prm), len(images), len(desc) // 8, len(progs), off, len(mask)])


def random_world(rng):
    tiles = rng.integers(-128, 128, (TILES, 64, 16))
    prm = np.stack([rng.integers(-(1 << 20), 1 << 20, ENTRIES), rng.integers(1 << 30, 1 << 31, ENTRIES), rng.integers(9, 14, ENTRIES)], 1)
    return tiles, prm, rng.integers(-128, 128, (3, WORDS * 8))


def run_model(tiles, prm, banks, prog):
    """Program model of docs/NET5_DESIGN.md (gseq_program_model.run) with all three ACT banks preset."""
    act, outs = [b.astype(np.int64).copy() for b in banks], []
    for s in prog:
        r = record(s); r0 = list(r); r0[0] = (r[0] & ~(0xF << 8)) | (1 << 10)                                    # the model presets bank 0 only
        o = pm.run(dict(tiles=tiles.astype(np.int64), params=prm.astype(np.int64), desc=np.array([r0]), net=np.array([1])), act[s["src"]])[0]
        act[s["dst"]][:len(o)] = o; outs.append(o)
    return outs


def rows_written(s):
    """Engine rows each row tile of a layer writes: 64, except the last tile of the general mode and the short dense codes."""
    if s["kind"] == "dense": return [8 * s["words"][0]] * s["R"]
    return [w if s["mode"] == 0 else 8 * w for w in s["words"]]


def keep_rows(prog):
    """{tile: rows with weights} for the tiles some layer of the program fills only partly (the smallest fill, if several layers share a tile)."""
    k = {}
    for s in prog:
        for r, n in enumerate(rows_written(s)):
            if n < 64:
                for c in range(s["C"]): t = s["tbase"] + r * s["C"] + c; k[t] = min(n, k.get(t, 64))
    return k


def make_random(d, progs, seed, fill=64):
    """fill < 64: every tile of the world keeps only its first fill rows (worlds of one dense code need no clearing then)."""
    rng = np.random.default_rng(seed)
    tiles, prm, banks = random_world(rng)
    tiles[:, fill:] = 0
    out = []
    for p in progs:
        keep, t = {k: n for k, n in keep_rows(p).items() if n < fill}, tiles
        if keep:
            t = tiles.copy()
            for k, n in keep.items(): t[k, n:] = 0
        out.append(([record(s) for s in p], 0, run_model(t, prm, banks, p), keep))
    write_world(d, tiles, prm, [banks.reshape(-1)], out)


def nets(d):
    import hopcim_flow as hf
    for name, path, vec in (("cnn_s", os.path.expanduser("~/APlus_Project/ml_zoo_kws/cnn_dnn_fec0bb5/cnn_s_quantized.tflite"), "net5_vec"),
                            ("dnn_s", hf.SELF_CHECK_MODELS["dnn_s"], "net4_vec"), ("ad", hf.SELF_CHECK_MODELS["ad"], None)):
        g = hf.parse(path); L = hf.map_gseq(g, "net5"); tmp = f"{d}/{name}_prog"
        hf.emit_dense(g, L, tmp, path, "net5"); p = pm.load(tmp); n_in = int(p["net"][3])
        if vec:
            nw = 2 * ((n_in + 7) // 8)
            x = pm.hexwords(os.path.join(HERE, "..", "tb", vec), "win.hex")[:20 * nw].tobytes()
            x = np.frombuffer(x, np.int8).reshape(20, -1)[:, :n_in]
        else: x = np.random.default_rng(SEED).integers(-128, 128, (20, n_in))
        outs, imgs, progs = pm.run(p, x), [], []
        for i in range(20):
            im = np.zeros((3, WORDS * 8), np.int64); im[0, :n_in] = x[i]; imgs.append(im.reshape(-1))
            progs.append(([[int(v) for v in r] for r in p["desc"]], i, [o[i] for o in outs], {}))
        write_world(f"{d}/{name}", p["tiles"], p["params"], imgs, progs)
        json.dump([int(v) for v in np.cumsum([l["cycles"] for l in L])], open(f"{d}/{name}_cycles.json", "w"))


def check(want, path):
    got = {}
    for l in open(path):
        c, n, v = map(int, l.split()); got[c, n] = v
    miss = sum((c, n) not in got for c, w in enumerate(want) for n in range(1, len(w) + 1))
    bad = [(c, n, got[c, n], w[n - 1]) for c, w in enumerate(want) for n in range(1, len(w) + 1) if (c, n) in got and got[c, n] != w[n - 1]]
    return len(got), miss, bad


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "nets": nets(sys.argv[2]); sys.exit()
    if cmd == "practice":
        rng = np.random.default_rng(SEED + 99); single, multi = cases()
        make_random(sys.argv[2], [single[i] for i in rng.choice(len(single), 12, replace=False) if positions(single[i][0]) <= 64] + [multi[i][:3] for i in range(4)], SEED + 99); sys.exit()
    single, multi = cases()
    want = [[int(v) for v in rule_cycles(timing(p))] for p in single + multi]
    if cmd == "predict":
        bad = sum(w != contract_cycles(timing(p)) for p, w in zip(single + multi, want))
        ng, nd = len(general_shapes()), len(dense_shapes())
        res = dict(general_shapes=ng, dense_shapes=nd, single_cases=len(single), programs=len(multi), layers_in_programs=sum(map(len, multi)),
                   predicted_cycles_single=sum(w[-1] for w in want[:len(single)]), gather_paced_shapes=sum(max(s["words"]) > 9 for s in general_shapes()),
                   contract_differs_from_rule=bad, rule="ad_sched.gseq_cycles + 1 per layer + 9 for the first (net5)", seed=SEED,
                   cases_sha256=hashlib.sha256(json.dumps(single + multi, sort_keys=True).encode()).hexdigest(),
                   predictions_sha256=hashlib.sha256(json.dumps(want).encode()).hexdigest())
        json.dump(res, open(f"{HERE}/sweep_prediction.json", "w"), indent=1); print(json.dumps(res, indent=1))
    else:
        parts = dict(general=[p for p in single if p[0]["kind"] == "general"], programs=multi,
                     **{f"dense{k}": [p for p in single if p[0].get("code") == k] for k in range(4)})
        if cmd == "sweep":                                   # two data sets: weights, biases, inputs; the records are the same
            for seed in (1, 2):
                for n, p in parts.items(): make_random(f"{sys.argv[2]}/{n}_{seed}", p, SEED + seed, 8 << int(n[-1]) if n.startswith("dense") else 64)
        elif cmd == "check":
            for f in sorted(os.listdir(sys.argv[2])):
                if f.endswith(".cyc"):
                    w = [[int(v) for v in rule_cycles(timing(p))] for p in parts[f.rsplit("_", 1)[0]]]
                    n, miss, bad = check(w, os.path.join(sys.argv[2], f)); print(f"{f}: {n} runs, {miss} missing, {len(bad)} differ from the prediction", bad[:10])

#!/usr/bin/env python3
"""Step 3 of 3: verify the illustrations.

  ~/venvs/planenest/bin/python HopCIM_Illustrations/src/verify.py      (or python3: standard library only)

Checks, each printed as PASS/FAIL, and written to VERIFICATION.md:
  A. every fact in src/facts.py against its source (a regex in a frozen document, log, RTL file or patch;
     a value in data/extract.json from the golden models; or a formula over other facts);
  B. structural claims the figures draw, re-derived independently of facts.py: the tile allocation against
     the RTL's own comment and docs/SEQUENCER.md, pass counts against positions × passes per position, the
     tensor shapes, the tile layouts (which rows and columns of each tile hold weights), the gather rules;
  C. every rendered figure: the SVG, PDF and PNG exist and come from the same build, and every number
     printed in the SVG is a registered fact or a declared structural number (an index, an axis tick).
Exit status 0 only if everything passes.
"""
import hashlib
import json
import sys as _sys
_sys.dont_write_bytecode = True               # never run a stale facts.pyc
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(ROOT, "src"))
from facts import FACTS, h, hx, n  # noqa: E402
import structure  # noqa: E402

E = json.load(open(os.path.join(ROOT, "data", "extract.json")))
RESULTS = []                                      # (section, name, ok, detail)


def check(section, name, ok, detail=""):
    RESULTS.append((section, name, bool(ok), str(detail)))


def get(path):
    cur = E
    for k in path.split("."):
        cur = cur[int(k)] if isinstance(cur, list) else cur[k]
    return cur


def norm(x):
    s = str(x).replace(",", "").replace(" ", "").replace("\u2212", "-")
    try:
        return float(s)
    except ValueError:
        return s


def same(a, b):
    a, b = norm(a), norm(b)
    if isinstance(a, float) and isinstance(b, float):
        return abs(a - b) <= 1e-9 * max(1.0, abs(b))
    return a == b


def read(rel):
    with open(os.path.join(PROJECT, rel), encoding="utf-8", errors="replace") as f:
        return f.read()


# ------------------------------------------------------------------ A. facts
def check_facts():
    for key, (val, kind, src, sel) in FACTS.items():
        try:
            if kind == "re":
                m = re.search(sel, read(src))
                got = m.group(1) if m else None
                where = src
            elif kind == "ex":
                got, where = get(sel), f"data/extract.json:{sel}"
            else:
                got, where = eval(sel, {"n": n, "h": h, "hx": hx, "max": max}), f"= {sel}"
            check("A facts", key, got is not None and same(val, got), f"{val!r} vs {got!r} ({where})")
        except Exception as e:                    # noqa: BLE001
            check("A facts", key, False, f"{type(e).__name__}: {e}")


# ------------------------------------------------------------------ B. structure, re-derived
def check_structure():
    T = E["tiles"]
    occ = T["occupancy"]
    # tile allocation: what the mapping models build, against the RTL's comment and SEQUENCER.md
    used = set(T["used"])
    check("B structure", "tiles 0..68 hold weights, 69..127 are empty", used == set(range(69)), sorted(used)[-3:])
    seq = read("hopcim/rtl/cim_seq.sv")
    rtl_ok = all(s in seq for s in ["tiles +0 .. +3", "tiles +4+14l .. +13+14l", "tiles +14+14l .. +17+14l", "tile +60"])
    tb = n("t_conv1")
    derived = {}
    for j in range(4):
        derived[tb + j] = "L0"
    for l in range(4):
        for g in range(10):
            derived[tb + 4 + 14 * l + g] = f"L{1 + 2 * l}"
        for j in range(4):
            derived[tb + 14 + 14 * l + j] = f"L{2 + 2 * l}"
    derived[tb + 60] = "L9"
    model = {int(k): v for k, v in T["tile_layer"].items() if int(k) >= 8}
    check("B structure", "network tiles = RTL comment of cim_seq.sv (tbase 8: +0..3, +4+14l+g, +14+14l+j, +60)",
          rtl_ok and derived == model, f"{len(model)} tiles")
    sd = read("hopcim/docs/SEQUENCER.md")
    check("B structure", "SEQUENCER.md layer table uses the same offsets",
          all(s in sd for s in ["| +0 … +3 |", "| +4 + 14l + g |", "| +14 + 14l + j |", "| +60 |"]))
    fe_names = ["F1", "F3", "MEL00", "MEL01", "MEL11", "MEL12", "D1", "D2"]
    check("B structure", "front-end tiles 0..7 = F1 F3 MEL00 MEL01 MEL11 MEL12 D1 D2 (cim_map.py)",
          [T["tile_layer"][str(t)] for t in range(8)] == fe_names and "0 F1" in read("hopcim/model/cim_map.py"))
    check("B structure", "cim_fe.sv uses front-end slots 0..5, the window path tiles 6, 7",
          "slots 0..5" in read("hopcim/rtl/cim_fe.sv") and "tiles 6 and 7" in read("hopcim/docs/WINDOW_PATH.md"))
    # tile layouts drawn in figure 07
    lay = {
        "0": ("F1", [0, 15], [0, 15]), "1": ("F3", [0, 63], [0, 15]), "6": ("D1", [0, 39], [0, 15]),
        "7": ("D2", [0, 39], [0, 3]), "8": ("L0", [0, 39], [0, 15]), "12": ("L1", [0, 62], [0, 6]),
        "21": ("L1", [0, 56], [0, 0]), "22": ("L2", [0, 63], [0, 15]), "68": ("L9", [0, 63], [0, 11]),
    }
    for t, (name, rows, cols) in lay.items():
        o = occ[t]
        check("B structure", f"tile {t} ({name}) holds weights in rows {rows[0]}..{rows[1]}, columns {cols[0]}..{cols[1]}",
              o["layer"] == name and o["rows"] == rows and o["cols"] == cols, o)
    dw = occ["12"]
    check("B structure", "a depthwise tile is block diagonal: 63 weights, one per row (7 channels × 9 taps)",
          dw["nonzero"] == 63 and dw["nrows"] == 63 and dw["ncols"] == 7, dw)
    check("B structure", "the last depthwise group (tile 21) has 1 channel: 9 weights", occ["21"]["nonzero"] == 9, occ["21"])
    mel = [occ[str(t)] for t in (2, 3, 4, 5)]
    check("B structure", "the 4 mel tiles cover bins 1..63 and 64..127 only",
          mel[0]["rows"][0] == 1 and mel[1]["rows"][1] == 63 and mel[2]["rows"][0] >= 0 and mel[3]["rows"][1] == 63, mel)
    # passes = positions × passes per position (cim_seq.sv header: 4, 10, 4 passes/position; 1 FC pass)
    P = E["passes"]["net_per_layer"]
    check("B structure", "passes: L0 125×4, DW 125×10, PW 125×4, FC 1 (cim_seq.sv header) = 7,501",
          P["L0"] == 125 * 4 and all(P[f"L{1 + 2 * l}"] == 125 * 10 and P[f"L{2 + 2 * l}"] == 125 * 4 for l in range(4))
          and P["L9"] == 1 and sum(P.values()) == 7501 and "4 passes/position" in seq and "10 passes/position" in seq, P)
    per_tile = E["passes"]["net_per_tile"]
    check("B structure", "every conv/DW/PW tile runs 125 passes per inference (one per output position)",
          all(per_tile[str(t)] == 125 for t in range(8, 68)) and per_tile["68"] == 1)
    # tensor shapes
    S = E["example"]["layer_shapes"]
    check("B structure", "tensors: FEAT 49×10, every L0..L8 output 25×5×64, pool 64, logits 12",
          E["example"]["feat_shape"] == [49, 10] and all(S[k] == [25, 5, 64] for k in S if k.startswith("L") and k != "L9_fc")
          and S["pool"] == [64] and S["L9_fc"] == [12], S)
    W = {k: v["w_shape"] for k, v in E["network"]["layers"].items()}
    check("B structure", "weights: conv1 64×10×4×1, DW 1×3×3×64, PW 64×1×1×64, FC 12×64",
          W["L0"] == [64, 10, 4, 1] and W["L1"] == [1, 3, 3, 64] and W["L2"] == [64, 1, 1, 64] and W["L9"] == [12, 64], W)
    F = E["example"]["frame_shapes"]
    check("B structure", "front-end tensors: frame 480, padded 512, 16×32 matrices, 128 bins, 40 mel, 40 lraw",
          F["fr16"] == [480] and F["xb"] == [512] and F["X"] == [16, 32] and F["Ar"] == [16, 32] and F["Br"] == [16, 32]
          and F["mag"] == [128] and F["mel"] == [40] and F["lraw"] == [40], F)
    # widths cover the observed values (consistency only: the widths are worst-case design bounds)
    fx = E["survey"]["fe_x_range"]
    ok = (max(abs(v) for v in fx["0"]) < 2 ** (n("w_f1") - 1) and max(abs(v) for v in fx["1"]) < 2 ** (n("w_f3") - 1)
          and max(abs(v) for t in "2345" for v in fx[t]) < 2 ** (n("w_mel") - 1)
          and max(abs(v) for v in fx["6"]) < 2 ** (n("w_dct") - 1))
    check("B structure", f"observed pass inputs fit the widths 17/17/22/14 ({n('survey_frames')} frames)", ok, fx)
    nx = E["survey"]["net_x_range_conv1"] + E["survey"]["net_x_range_other"]
    check("B structure", "network pass inputs fit 9 bits signed", min(nx) >= -256 and max(nx) <= 255, nx)
    # gather rules drawn in figure 08 (cim_net_map.py)
    cnm = read("hopcim/model/cim_net_map.py")
    check("B structure", "conv1 gather: iy = 2 oy − 4 + fy, ix = 2 ox − 1 + fx, row 4 fy + fx",
          "iy, ix = 2 * oy - 4 + fy, 2 * ox - 1 + fx" in cnm and "v[4 * fy + fx] = x[iy, ix]" in cnm)
    check("B structure", "depthwise gather: row 7 (3 fy + fx) + n, iy = oy − 1 + fy",
          "v[7 * (3 * fy + fx) + n] = x[iy, ix, c]" in cnm and "iy, ix = oy - 1 + fy, ox - 1 + fx" in cnm)
    check("B structure", "ACT word {buffer, position, c / 7}, lane c mod 7; position 5 y + x (cim_seq.sv)",
          "word {buffer, position, c / 7}, lane c % 7" in seq and "input position 5 (y1 - 1) + (x1 - 1)" in seq)
    check("B structure", "FEAT: 4 byte lanes, lane b holds the columns = b mod 4 (cim_seq.sv)",
          "Lane b of\n  //   FEAT holds the columns = b mod 4" in seq)
    eng = read("hopcim/docs/ENGINE_SPEC.md")
    check("B structure", "engine storage: row r in lane r mod 8, columns 4q..4q+3 in bank q",
          "row `r` in lane `r mod 8`, columns 4q..4q+3 in bank q" in eng)
    check("B structure", "X banks: row r of bank k is entry {k, r[5:3]} of lane r[2:0]",
          "row `r` of bank `k` is entry `{k, r[5:3]}` of\nlane `r[2:0]`" in eng)
    cm = read("hopcim/model/cim_map.py")
    check("B structure", "step 1 gathers x[n1] = xb[32 n1 + n2]; step 3 gathers [Br | Bi] of row k1",
          "x[n1] = xb[32 n1 + n2]" in cm and "np.concatenate([Br[k1], Bi[k1]])" in cm)
    check("B structure", "cim_fe: x[15] = 0 in step 1 (the frame has 480 = 15 × 32 samples)",
          "r < 15 (x[15] = 0)" in read("hopcim/rtl/cim_fe.sv"))
    ep = read("hopcim/rtl/cim_endpoint.sv")
    check("B structure", "engine master priority: sequencer, then front-end, then CPU (cim_endpoint.sv)",
          "seq_busy ? seq_pass : (fe_owns ? fe_pass : (gnt && go))" in ep)
    # the hop (figure 12)
    aud, sim_ = read("hopcim/rtl/cim_audio.sv"), read("hopcim/model/stream_int.py")
    check("B structure", "a hop is 320 samples; at its end the front-end starts on frame h−1 and the network runs from hop 49 "
          "on (cim_audio.sv); HOP, NROW, NBLK = 320, 49, 50 (stream_int.py)",
          "hop h = samples 320 h .. 320 h + 319" in aud and "h >= 1: the front-end starts on the frame of samples 320 (h - 1)"
          in aud and "from hop 49 on" in aud and "HOP, NROW, NBLK = 320, 49, 50" in sim_)
    check("B structure", "the 1 s window = 50 hops = 16,000 samples; its 49 frames (480 samples, one per hop) end 160 samples "
          "before it does", n("block_ring") * n("hop") == n("ns") and (n("nfr") - 1) * n("hop") + n("win") + 160 == n("ns"))
    S = E["stream"]
    hexv = lambda rel: [int(t, 16) for t in read(rel).split()]          # noqa: E731
    lg = read("hopcim/sim/logs/stream_tb_cim_s.log")
    H = S["hops"]
    check("B structure", "figure 12's stream = the RTL test vectors that tb_cim_stream passed (every hop's lmx16, all-rows "
          "flag and window maximum; every decision's class)",
          hexv("hopcim/tb/stream_vec_cim/hops.hex") == [t & 0xFFFFFFFF for h in range(H) for t in
                                                        (S["lmx16"][h], S["all_rows"][h], S["window_max"][h])]
          and hexv("hopcim/tb/stream_vec_cim/meta.hex") == [H, S["decisions"]] + S["classes"]
          and "hops 150: 0 lmx16/maximum/flag mismatches" in lg
          and "decisions 101: 0 of 49490 features wrong, 0 logit/class errors" in lg, f"{H} hops, {S['decisions']} decisions")
    labels = ["down", "go", "left", "no", "off", "on", "right", "stop", "up", "yes", "_silence_", "_unknown_"]
    runs = S["class_runs"]
    per_hop = [lab for r0, r1, lab in runs for _ in range(r0, r1 + 1)]
    check("B structure", "figure 12's decision runs cover hops 49..149 without gaps and equal the per-hop classes",
          runs[0][0] == S["first_decision_hop"] == 49 and runs[-1][1] == H - 1
          and all(a[1] + 1 == b[0] for a, b in zip(runs, runs[1:])) and per_hop == [labels[c] for c in S["classes"]], runs)
    check("B structure", "the windows of the decisions at hops 49, 99, 149 are exactly the three clips, each classified as "
          "its own label", S["window_equals_clip"] == dict(zip(["49", "99", "149"], S["clip_labels"])), S["window_equals_clip"])
    check("B structure", "all-rows flags: the 31 hops drawn = the flags; 24 of them at decision hops",
          sum(S["all_rows"]) == n("st_all") and sum(S["all_rows"][49:]) == n("st_chg"))


def check_registry():
    """Figures 13 and 14: every module and connection drawn has its source lines (src/structure.py)."""
    cache = {}

    def src(rel):
        if rel not in cache:
            cache[rel] = read(rel)
        return cache[rel]

    # the X-HEEP tree used as evidence is the one HopCIM generates: compare with the pinned hashes
    pinned = {}
    for line in read("hopcim/xheep/generated.sha256").splitlines():
        if line.strip():
            d, f = line.split(None, 1)
            pinned["planenest/hw/x-heep/" + f.strip()] = d
    used = sorted({f for reg in (structure.NODES, structure.EDGES) for val in reg.values() for f, _ in val[-1]}
                  | {val[2] for val in FACTS.values() if val[1] == "re"})
    gen = [f for f in used if f in pinned]
    bad = [f for f in gen if hashlib.sha256(open(os.path.join(PROJECT, f), "rb").read()).hexdigest() != pinned[f]]
    check("B structure", f"X-HEEP files used as evidence: the {len(gen)} generated ones equal "
          "hopcim/xheep/generated.sha256", len(gen) >= 8 and not bad, bad or gen)
    for kind, reg in (("module", structure.NODES), ("connection", structure.EDGES)):
        for key, val in reg.items():
            miss = [f"{f}: {rx[:60]}" for f, rx in val[-1] if not re.search(rx, src(f), re.S)]
            check("B structure", f"fig {val[0]} {kind} {key}: {len(val[-1])} source line(s)", not miss, miss)
    for key, (fig, _, parent, _) in structure.NODES.items():
        if parent is not None:
            check("B structure", f"fig {fig} module {key} sits in {parent}", structure.NODES[parent][0] == fig)
    ends = set(structure.NODES) | {"pins", "cpu"}
    check("B structure", "every connection joins registered modules",
          all(a in ends and b in ends for _, a, b, _, _ in structure.EDGES.values()))
    man = json.load(open(os.path.join(ROOT, "data", "figures_manifest.json")))
    drawn = {f["name"][:2]: f.get("drawn") for f in man["figures"]}
    for fig in (13, 14):
        reg = sorted([k for k, v in structure.NODES.items() if v[0] == fig] + [k for k, v in structure.EDGES.items() if v[0] == fig])
        got = sorted(drawn.get(str(fig)) or [])
        check("B structure", f"figure {fig} draws exactly the {len(reg)} registered modules and connections", got == reg,
              f"not drawn: {sorted(set(reg) - set(got))}, unregistered: {sorted(set(got) - set(reg))}")


# ------------------------------------------------------------------ C. rendered figures
NUM = re.compile(r"(?<![A-Za-z_\d.^])[-−]?\d[\d,]*(?:\.\d+)?")


def svg_numbers(path):
    txt = open(path, encoding="utf-8").read()
    out = []
    for m in re.finditer(r"<text[^>]*>(.*?)</text>", txt, re.S):
        s = re.sub(r"<[^>]+>", " ", m.group(1))
        s = s.replace("&#8722;", "-").replace("\u2212", "-").replace("&amp;", "&")
        for tok in NUM.findall(s):
            t = tok.rstrip(",")
            if t:
                out.append(t)
    return out


def check_figures():
    man_path = os.path.join(ROOT, "data", "figures_manifest.json")
    if not os.path.exists(man_path):
        check("C figures", "figures built", False, "data/figures_manifest.json missing: run make_figures.py")
        return
    man = json.load(open(man_path))
    allowed_facts = {norm(v[0]) for k, v in FACTS.items() if not k.startswith("_")}
    allowed_hex = {v[0] for k, v in FACTS.items() if not k.startswith("_") and v[0].startswith("0x")}
    for fig in man["figures"]:
        name = fig["name"]
        paths = {ext: os.path.join(ROOT, "figures", f"{name}.{ext}") for ext in ("svg", "pdf", "png")}
        ok = all(os.path.exists(p) for p in paths.values())
        if ok:
            ok = all(hashlib.sha256(open(p, "rb").read()).hexdigest() == fig["sha256"][ext] for ext, p in paths.items())
        check("C figures", f"{name}: svg, pdf, png present and from this build", ok)
        if not os.path.exists(paths["svg"]):
            continue
        structural = {norm(x) for x in fig["structural"]}
        bad = []
        nums = svg_numbers(paths["svg"])
        for t in nums:
            v = norm(t)
            if isinstance(v, float) and v.is_integer() and 0 <= v <= 16:
                continue                              # indices and small counts
            if v in allowed_facts or v in structural:
                continue
            bad.append(t)
        check("C figures", f"{name}: every printed number is a verified fact or a declared structural number "
              f"({len(nums)} numbers)", not bad, f"unexplained: {sorted(set(bad))}" if bad else "")
        if fig.get("hex_audit"):
            txt = open(paths["svg"], encoding="utf-8").read()
            hexs = [t for m in re.finditer(r"<text[^>]*>(.*?)</text>", txt, re.S) for t in re.findall(r"0x[0-9A-Fa-f_]+", m.group(1))]
            badh = sorted({t for t in hexs if t not in allowed_hex})
            check("C figures", f"{name}: every printed address is a verified fact ({len(hexs)} addresses)", hexs and not badh,
                  f"unexplained: {badh}" if badh else "")


def main():
    check_facts()
    check_structure()
    check_registry()
    check_figures()
    lines = ["# Verification of the illustrations", "",
             "Produced by `src/verify.py` (do not edit). Sections: A, every number a figure prints against its source; "
             "B, the structure the figures draw, re-derived from the models, RTL and documents; C, the rendered figures.", ""]
    sec = None
    npass = sum(r[2] for r in RESULTS)
    for s, name, ok, det in RESULTS:
        if s != sec:
            lines += ["", f"## {s}", "", "| | Check | Detail |", "|---|---|---|"]
            sec = s
        det = det.replace("|", "\\|").replace("\n", " ")
        if len(det) > 160:
            det = det[:157] + "..."
        lines.append(f"| {'PASS' if ok else '**FAIL**'} | {name} | {det} |")
    lines += ["", f"**{npass} of {len(RESULTS)} checks pass.**", ""]
    with open(os.path.join(ROOT, "VERIFICATION.md"), "w") as f:
        f.write("\n".join(lines))
    for s, name, ok, det in RESULTS:
        if not ok:
            print(f"FAIL [{s}] {name}: {det}")
    print(f"{npass} of {len(RESULTS)} checks pass")
    return 0 if npass == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())

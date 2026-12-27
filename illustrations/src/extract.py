#!/usr/bin/env python3
"""Step 1 of 3: run HopCIM's bit-exact golden and mapping models on real test clips and record
everything the figures draw: tensor shapes and values at every stage, the contents of all 128 CIM
tiles, the pass count of every tile, and the value ranges that the input widths must cover.

Run with the planenest venv (numpy 2, scipy), from anywhere:
    ~/venvs/planenest/bin/python HopCIM_Illustrations/src/extract.py
Writes data/extract.json (numbers) and data/extract.npz (arrays). Nothing here is typed in: every
value comes from hopcim/model/{mfcc_int,cim_map,dscnn_int,cim_net_map,pdm_dec}.py, and every
mapped computation is asserted equal to its golden model before anything is saved.
"""
import glob
import json
import os
import sys
import wave
from collections import Counter

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # HopCIM_Illustrations
PROJECT = os.path.dirname(ROOT)                                          # ~/APlus_Project
MODEL = os.path.join(PROJECT, "hopcim", "model")
TEST = os.path.join(PROJECT, "kws_gate", "data", "test")
sys.path.insert(0, MODEL)

import cim_map as cm          # noqa: E402  front-end mapping model (8 tiles)
import cim_net_map as cn      # noqa: E402  network mapping model (61 tiles)
import dscnn_int as d         # noqa: E402  TFLite-reference-exact DS-CNN
import mfcc_int as mi         # noqa: E402  integer MFCC golden model
import pdm_dec as pd          # noqa: E402  microphone decimator golden model

EXAMPLE_CLIP = os.path.join("yes", "022cd682_nohash_0.wav")    # the clip of docs/MFCC_INT_SPEC.md §4
LABELS = ["down", "go", "left", "no", "off", "on", "right", "stop", "up", "yes", "_silence_", "_unknown_"]
N_SURVEY = 98                                                     # clips for the value-range survey


def load(path):
    with wave.open(path, "rb") as w:
        x16 = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.int64)
    x = np.zeros(mi.NS, np.int64)
    x[:len(x16)] = x16
    return x16, x


# ------------------------------------------------------------------ pass counting (wraps the mapping models)
FE_CALLS, NET_CALLS, FE_X, NET_X = Counter(), Counter(), {}, {}
_fe_pass, _net_pass = cm.cim_pass, cn.cim_pass


def fe_pass(tile, x, b, acc=None):
    FE_CALLS[int(tile)] += 1
    xx = np.asarray(x, np.int64)
    lo, hi = FE_X.get(int(tile), (0, 0))
    FE_X[int(tile)] = (min(lo, int(xx.min())), max(hi, int(xx.max())))
    assert len(xx) <= 64
    return _fe_pass(tile, x, b, acc)


def net_pass(tile, x):
    NET_CALLS[int(tile)] += 1
    xx = np.asarray(x, np.int64)
    lo, hi = NET_X.get(int(tile), (0, 0))
    NET_X[int(tile)] = (min(lo, int(xx.min())), max(hi, int(xx.max())))
    return _net_pass(tile, x)


cm.cim_pass, cn.cim_pass = fe_pass, net_pass


# ------------------------------------------------------------------ front-end, one frame, every intermediate
def frame_trace(fr16):
    """mfcc_int.frame_lraw step by step, with cim_map's pass structure for steps 1 and 3."""
    t = {}
    buf = np.zeros(mi.NFFT, np.int64)
    buf[:mi.WIN] = fr16.astype(np.int64) * mi.HANN_Q15
    peak = int(np.abs(buf).max())
    sh = peak.bit_length() - 1 - 14
    xb = mi.rshift(buf, sh) if sh > 0 else np.left_shift(buf, -sh)
    X = xb.reshape(mi.N1, mi.N2)                                  # X[n1, n2] = xb[32 n1 + n2]
    A = mi.rshift(X.T @ mi.M1q, 11)
    Ar, Ai = A[:, :mi.N1].T, A[:, mi.N1:].T                       # [k1, n2]
    Br = mi.rshift(Ar * mi.TWr - Ai * mi.TWi, 14)
    Bi = mi.rshift(Ar * mi.TWi + Ai * mi.TWr, 14)
    Xs = mi.rshift(np.concatenate([Br, Bi], 1) @ mi.M3q, 9)
    re, im = np.zeros(mi.NB, np.int64), np.zeros(mi.NB, np.int64)
    re[mi.BIN[mi.VALID]], im[mi.BIN[mi.VALID]] = Xs[:, :mi.K2][mi.VALID], Xs[:, mi.K2:][mi.VALID]
    mag = mi.isqrt(re * re + im * im)
    mel = mag @ mi.MELq
    lraw = mi.log2_q8(np.maximum(mel, 1)) * 256 + 65536 * (sh + 5) - mi.K16
    lraw = np.where(mel > 0, lraw, mi.ZERO)
    assert np.array_equal(lraw, mi.frame_lraw(fr16))
    t.update(fr16=fr16.astype(np.int64), buf=buf, xb=xb, X=X, Ar=Ar, Ai=Ai, TWr=mi.TWr.astype(np.int64),
             TWi=mi.TWi.astype(np.int64), Br=Br, Bi=Bi, re=re[:128], im=im[:128], mag=mag[:128], mel=mel, lraw=lraw)
    return t, peak, sh


def read_hex(rel):
    with open(os.path.join(PROJECT, "hopcim", rel)) as f:
        return [int(t, 16) for t in f.read().split()]


def stream_section(arr):
    """Hop by hop through the 3-s stream of tb_cim_stream (model/gen_stream_vectors.py: netvec clips 2, 17, 9),
    with the streaming golden model (model/stream_int.py). Asserted before anything is kept:
      - every decision's window equals the per-window reference (mfcc_int.cim_mfcc_int of the last 16,000 samples);
      - every new frame's lraw from the mapping model (cim_map, the CIM passes) equals the golden one;
      - every hop's (lmx16, all-rows flag, window maximum) and every decision's class equal the RTL test vectors
        tb/stream_vec_cim/{hops,meta,samples}.hex, which tb_cim_stream passed with the RTL (sim/logs/stream_tb_cim_s.log)."""
    import gen_net
    import gen_stream_vectors as gsv
    import stream_int as si
    x = gsv.stream()
    files = []
    for lab in gen_net.LABELS:                    # the selection of stream_int.speech_stream
        files += sorted(glob.glob(os.path.join(gen_net.TEST, lab, "*.wav")))
    sel = files[::len(files) // 20][:20]
    names = [os.path.relpath(sel[i], gen_net.TEST) for i in gsv.STREAM_CLIPS]
    assert np.array_equal(np.concatenate([load(sel[i])[1] for i in gsv.STREAM_CLIPS]), x)
    sm = si.StreamModel()
    H = len(x) // si.HOP
    lmx, allf, wmax, frames, classes, logits = [], [], [], [], [], []
    for h in range(H):
        na = sm.n_all
        f = sm.hop(x, h)
        lmx.append(int(sm.lmx))
        allf.append(int(sm.n_all > na))
        wmax.append(int(sm.bmax.max()))
        if h >= 1:
            m = h - 1
            row = sm.lraw[m % si.NROW].copy()
            assert np.array_equal(cm.frame_lraw_mapped(x[si.HOP * m: si.HOP * m + mi.WIN]), row)
            frames.append(row)
        if f is not None:
            assert np.array_equal(f, si.window_ref(x, h))
            y = d.forward(f)
            logits.append([int(t) for t in y])
            classes.append(int(np.argmax(y)))
    hv = read_hex("tb/stream_vec_cim/hops.hex")
    assert hv == [t & 0xFFFFFFFF for h in range(H) for t in (lmx[h], allf[h], wmax[h])]
    assert read_hex("tb/stream_vec_cim/meta.hex") == [H, len(classes)] + classes
    assert read_hex("tb/stream_vec_cim/samples.hex") == [int(t) & 0xFFFF for t in x]
    first = H - len(classes)
    runs, h0 = [], first
    for i in range(1, len(classes) + 1):          # runs of equal decisions, by hop
        if i == len(classes) or classes[i] != classes[i - 1]:
            runs.append([h0, first + i - 1, LABELS[classes[i - 1]]])
            h0 = first + i
    e = [int(np.abs(x[si.HOP * (h - 3): si.HOP * (h + 1)]).sum()) for h in range(3, 49)]
    arr["st_x"], arr["st_lraw"] = x.astype(np.int64), np.stack(frames).astype(np.int64)
    arr["st_all"], arr["st_lmx"], arr["st_wmax"] = (np.array(allf, np.int64), np.array(lmx, np.int64),
                                                      np.array(wmax, np.int64))
    arr["st_class"], arr["st_logits"] = np.array(classes, np.int64), np.array(logits, np.int64)
    return {"clips": names, "clip_labels": [n.split(os.sep)[0] for n in names], "hops": H, "decisions": len(classes),
            "frames": len(frames), "first_decision_hop": first, "n_all_hops": sum(allf),
            "n_all_decisions": sum(allf[first:]), "class_runs": runs, "wave_h": 3 + int(np.argmax(e)),
            "window_equals_clip": {str(first + 50 * i): LABELS[classes[50 * i]] for i in range(len(names))},
            "lmx16": lmx, "all_rows": allf, "window_max": wmax, "classes": classes}


def main():
    files = sorted(glob.glob(os.path.join(TEST, "*", "*.wav")))
    assert len(files) == 4890, len(files)
    out, arr = {}, {}

    # ---- the example clip: front-end, window path, network
    x16, x = load(os.path.join(TEST, EXAMPLE_CLIP))
    lraw_all = np.stack([mi.frame_lraw(x[f * mi.HOP: f * mi.HOP + mi.WIN]) for f in range(mi.NFR)])
    energy = [int(np.abs(x[f * mi.HOP: f * mi.HOP + mi.WIN]).sum()) for f in range(mi.NFR)]
    fex = int(np.argmax(energy))                                  # the loudest frame illustrates the front-end
    FE_CALLS.clear()
    lb = cm.frame_lraw_mapped(x[fex * mi.HOP: fex * mi.HOP + mi.WIN])
    fe_frame_calls = dict(FE_CALLS)
    tr, peak, sh = frame_trace(x[fex * mi.HOP: fex * mi.HOP + mi.WIN])
    assert np.array_equal(lb, tr["lraw"])
    lmx16 = mi.log2fix16(int(x16.max()))
    lmq = mi.rshift((lraw_all - lmx16) * mi.LN2_Q16, 24)
    lmq = np.where(lraw_all == mi.ZERO, mi.FLOOR_Q8, np.maximum(lmq, mi.FLOOR_Q8))
    dct_acc = lmq @ mi.DCTq
    feat = mi.finish(lraw_all, lmx16)
    assert np.array_equal(feat.reshape(49, 10, 1), mi.cim_mfcc_int(x16))
    FE_CALLS.clear()
    feat_m = np.stack([cm.finish_mapped(lraw_all[f], lmx16) for f in range(mi.NFR)])
    dct_calls = dict(FE_CALLS)
    assert np.array_equal(feat_m, feat)
    logits, acts = d.forward(feat, keep=True)
    NET_CALLS.clear()
    logits_m = cn.forward_mapped(feat)
    net_calls = dict(NET_CALLS)
    assert np.array_equal(logits_m, logits)
    for k, v in tr.items():
        arr[f"fe_{k}"] = v
    arr["hann_q15"], arr["mel_q"], arr["dct_q"] = (mi.HANN_Q15.astype(np.int64), mi.MELq[:128].astype(np.int64),
                                                   mi.DCTq.astype(np.int64))
    assert not mi.MELq[128:].any()
    arr["wp_lraw"], arr["wp_lmq"], arr["wp_dct_acc"], arr["feat"] = lraw_all, lmq, dct_acc, feat.astype(np.int64)
    names = ["L0_conv1"] + [f"L{1 + 2 * b}_dw{b}" if i == 0 else f"L{2 + 2 * b}_pw{b}" for b in range(4) for i in range(2)] \
        + ["pool", "L9_fc"]
    for n, a in zip(names, acts):
        arr[f"act_{n}"] = np.asarray(a, np.int64)
    out["example"] = {
        "clip": EXAMPLE_CLIP, "label": "yes", "frame": fex, "frame_peak": peak, "block_exponent": sh,
        "clip_max": int(x16.max()), "lmx16": int(lmx16), "logits": [int(v) for v in logits],
        "class": int(np.argmax(logits)), "class_name": LABELS[int(np.argmax(logits))],
        "layer_shapes": {n: list(np.asarray(a).shape) for n, a in zip(names, acts)},
        "layer_ranges": {n: [int(np.min(a)), int(np.max(a))] for n, a in zip(names, acts)},
        "feat_shape": list(feat.shape), "lraw_shape": list(lraw_all.shape), "lmq_range": [int(lmq.min()), int(lmq.max())],
        "frame_shapes": {k: list(np.asarray(v).shape) for k, v in tr.items()},
        "frame_ranges": {k: [int(np.min(v)), int(np.max(v))] for k, v in tr.items()},
    }

    # ---- pass counts
    tile_layer = {}
    for t in range(8):
        tile_layer[t] = ["F1", "F3", "MEL00", "MEL01", "MEL11", "MEL12", "D1", "D2"][t]
    for j in range(4):
        tile_layer[cn.T_CONV1 + j] = "L0"
    for l in range(4):
        for g in range(10):
            tile_layer[cn.t_dw(l) + g] = f"L{1 + 2 * l}"
        for j in range(4):
            tile_layer[cn.t_pw(l) + j] = f"L{2 + 2 * l}"
    tile_layer[cn.T_FC] = "L9"
    per_layer = Counter()
    for t, n in net_calls.items():
        per_layer[tile_layer[t]] += n
    out["passes"] = {
        "fe_frame_per_tile": {str(k): v for k, v in sorted(fe_frame_calls.items())},
        "fe_frame_total": sum(fe_frame_calls.values()),
        "dct_per_row_per_tile": {str(k): v // mi.NFR for k, v in sorted(dct_calls.items())},
        "net_per_tile": {str(k): v for k, v in sorted(net_calls.items())},
        "net_per_layer": dict(sorted(per_layer.items(), key=lambda kv: int(kv[0][1:]))),
        "net_total": sum(net_calls.values()),
        "net_formula": cn.PASSES,
    }

    # ---- the 128 tiles
    tiles = cn.TILES.astype(np.int64).copy()
    assert not tiles[:8].any()
    tiles[:8] = cm.TILES.astype(np.int64)
    arr["tiles"] = tiles
    used = [t for t in range(128) if tiles[t].any()]
    occ = {}
    for t in used:
        nz = tiles[t] != 0
        rows, cols = np.where(nz.any(1))[0], np.where(nz.any(0))[0]
        occ[str(t)] = {"layer": tile_layer[t], "nonzero": int(nz.sum()), "rows": [int(rows.min()), int(rows.max())],
                       "cols": [int(cols.min()), int(cols.max())], "nrows": int(len(rows)), "ncols": int(len(cols))}
    out["tiles"] = {"used": used, "n_used": len(used), "n_free": 128 - len(used), "occupancy": occ,
                    "tile_layer": {str(k): v for k, v in sorted(tile_layer.items())},
                    "T_CONV1": cn.T_CONV1, "T_FC": cn.T_FC, "t_dw": [cn.t_dw(l) for l in range(4)],
                    "t_pw": [cn.t_pw(l) for l in range(4)]}

    # ---- network parameters
    P = d.P
    lay = {}
    for L in range(10):
        w = P[f"L{L}_w"]
        lay[f"L{L}"] = {"kind": str(P[f"L{L}_kind"]), "w_shape": list(w.shape), "n_w": int(w.size),
                        "zin": int(P[f"L{L}_zin"]), "zout": int(P[f"L{L}_zout"]),
                        "shift_range": [int(P[f"L{L}_sh"].min()), int(P[f"L{L}_sh"].max())],
                        "n_bias": int(P[f"L{L}_b"].size)}
    macs = {"L0": 25 * 5 * 64 * 40, "dw": 25 * 5 * 64 * 9, "pw": 25 * 5 * 64 * 64, "fc": 64 * 12}
    out["network"] = {"layers": lay, "n_weights": int(sum(v["n_w"] for v in lay.values())),
                      "n_bias": int(sum(v["n_bias"] for v in lay.values())), "macs": macs,
                      "macs_total": macs["L0"] + 4 * (macs["dw"] + macs["pw"]) + macs["fc"],
                      "in_zp": int(P["in_zp"]), "in_scale": float(P["in_scale"]), "XB": cn.XB}

    # ---- front-end constants
    out["mfcc"] = {k: int(getattr(mi, k)) for k in ["NS", "WIN", "HOP", "NFFT", "NMEL", "NMFCC", "NFR", "N1", "N2",
                                                     "K16", "LN2_Q16", "FLOOR_Q8", "RQ_M", "RQ_F", "IN_ZP"]}
    out["mfcc"]["widths"] = {"F1": cm.B_F1, "F3": cm.B_F3, "MEL": cm.B_MEL, "DCT": cm.B_DCT}
    out["mfcc"]["mel_band_bins"] = [int(np.where(mi.MELq.any(1))[0].min()), int(np.where(mi.MELq.any(1))[0].max())]
    out["pdm"] = {"FS_OUT": pd.FS_OUT, "R": pd.R, "N_CIC": pd.N_CIC, "FS_PDM": pd.FS_PDM, "NTAP": pd.NTAP,
                  "H_FRAC": pd.H_FRAC}

    # ---- value-range survey: observed pass inputs against the widths (worst-case bounds in the design)
    FE_X.clear(), NET_X.clear()
    frames = 0
    survey = files[::len(files) // N_SURVEY][:N_SURVEY]
    for p in survey:
        s16, s = load(p)
        if int(s16.max()) <= 0:
            continue
        lm = mi.log2fix16(int(s16.max()))
        la = []
        for f in range(mi.NFR):
            l1 = cm.frame_lraw_mapped(s[f * mi.HOP: f * mi.HOP + mi.WIN])
            la.append(l1)
            frames += 1
        la = np.stack(la)
        q = np.stack([cm.finish_mapped(la[f], lm) for f in range(mi.NFR)])
        assert np.array_equal(q, mi.cim_mfcc_int(s16).reshape(49, 10))
        assert np.array_equal(cn.forward_mapped(q), d.forward(q))
    out["survey"] = {"clips": len(survey), "frames": frames,
                     "fe_x_range": {str(k): list(v) for k, v in sorted(FE_X.items())},
                     "net_x_range_conv1": [min(NET_X[t][0] for t in range(8, 12)), max(NET_X[t][1] for t in range(8, 12))],
                     "net_x_range_other": [min(v[0] for t, v in NET_X.items() if t >= 12),
                                           max(v[1] for t, v in NET_X.items() if t >= 12)]}

    out["stream"] = stream_section(arr)

    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    with open(os.path.join(ROOT, "data", "extract.json"), "w") as f:
        json.dump(out, f, indent=1, sort_keys=True)
    np.savez_compressed(os.path.join(ROOT, "data", "extract.npz"), **arr)
    print(f"example {EXAMPLE_CLIP}: frame {fex}, class {out['example']['class_name']}; "
          f"front-end passes/frame {out['passes']['fe_frame_total']}, network passes {out['passes']['net_total']}; "
          f"tiles used {len(used)}; survey {len(survey)} clips, {frames} frames, all mapped = golden")


if __name__ == "__main__":
    main()

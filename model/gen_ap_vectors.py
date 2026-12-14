#!/usr/bin/env python3
"""Test vectors for tb_cim_ap (HopCIM-AP live path, docs/HOPCIM_AP_GATES.md AP1/AP2), in hopcim/tb/ap_vec/:
a 3.8-s stream through the sigma-delta microphone model and the hardware decimator, as gen_mic_vectors.py:
  - hops 0-59: a noise floor (Gaussian, RMS 30);
  - hops 60-109: the GSC keyword "left" (netvec clip 2) over the floor;
  - the floor again, then a loud onset (a 1-kHz tone, amplitude 4000) that starts inside hop ONSET, so that this
    hop's window maximum reaches the threshold but the previous hop's does not (ring slot 49: the gate must use the
    current hop's maximum, mutant (c));
  - ONSET = 49 + 16 x 8, a scheduled decision at k = 1 and at k = 16; the stream ends 12 hops later.
Files:
  bits.hex      the PDM bit stream (one bit per line)
  logits.hex    per decision hop h = 49 .. n - 1: the golden int8 logits of the window (cim front-end)
  meta.hex      n bits, n hops, then per decision hop: class | launched << 4
  track.hex     per hop: the tracker F after the hop (hopcim_ap.tracker), 16 bits
  hops.hex      per hop: the hop maximum bm (signed 16 bits), for the record
The launch mask is hopcim_ap.gate(bm) on the decimated stream; the bench takes the decisions of its k."""
import os
import sys

import numpy as np

import dscnn_int as d
import hopcim_ap as ap
import pdm_dec as pd
import stream_int as si
from gen_stream_vectors import write

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "tb", "ap_vec")
N_HOPS, KW_HOP, ONSET = 190, 60, 49 + 16 * 8


def stimulus():
    rng = np.random.default_rng(2027)
    x = rng.normal(0.0, 30.0, N_HOPS * si.HOP)
    kw = si.speech_stream(20)[16000 * 2: 16000 * 3].astype(np.float64)        # "left"
    x[KW_HOP * si.HOP: KW_HOP * si.HOP + len(kw)] += kw
    t = np.arange(ONSET * si.HOP + 200, N_HOPS * si.HOP)
    x[t] += 4000.0 * np.sin(2 * np.pi * 1000.0 * (t - t[0]) / 16000.0)
    return np.clip(np.round(x), -32768, 32767).astype(np.int64)


def main():
    os.makedirs(OUT, exist_ok=True)
    x = stimulus()
    bits = pd.pdm_from_audio(x)
    y = np.asarray(pd.decimate(bits), np.int64)
    n = len(y) // si.HOP
    bm = y[:n * si.HOP].reshape(n, si.HOP).max(axis=1)
    F = ap.tracker(bm)
    g = ap.gate(bm)                                   # per decision hop 49 .. n - 1
    W = np.lib.stride_tricks.sliding_window_view(bm, 50).max(axis=1)
    prev = np.concatenate([[False], W[:-1] >= ap.threshold(bm)[50:]])   # mutant (c): the previous hop's maximum
    sm = si.StreamModel(False)
    lg = []
    for h in range(n):
        f = sm.hop(y, h)
        if f is not None:
            lg.append(np.asarray(d.forward(f)).astype(np.int64))
    lg = np.stack(lg)
    assert len(lg) == n - 49 == len(g)
    cls = np.argmax(lg, axis=1)
    j = ONSET - 49
    assert g[j] and not prev[j], "the onset hop must separate the gate from mutant (c)"
    assert not g[j - 1], "the hop before the onset must be skipped"
    for k in (1, 16):
        m = g[::k]
        assert m.any() and (~m).any(), f"k = {k}: launches and skips both needed"
    with open(os.path.join(OUT, "bits.hex"), "w") as f:
        f.write("\n".join(str(int(b)) for b in bits) + "\n")
    write(os.path.join(OUT, "logits.hex"), lg.reshape(-1), 2)
    write(os.path.join(OUT, "meta.hex"), [len(bits), n] + [int(c) | (int(v) << 4) for c, v in zip(cls, g)], 8)
    write(os.path.join(OUT, "track.hex"), F, 4)
    write(os.path.join(OUT, "hops.hex"), bm, 4)
    for k in (1, 16):
        idx = np.arange(0, len(g), k)
        print(f"k = {k}: {len(idx)} scheduled decisions, {int(g[idx].sum())} launched, {int((~g[idx]).sum())} skipped; "
              f"launched hops {list(49 + idx[g[idx]])[:12]}{' ...' if g[idx].sum() > 12 else ''}")
    print(f"{len(bits)} PDM bits, {n} hops; floor F {int(F[55])} (threshold {(20 * int(F[55])) >> 3}); keyword hop maximum "
          f"{int(bm[KW_HOP:KW_HOP + 50].max())}; onset hop {ONSET}: maximum {int(bm[ONSET])}, previous window maximum "
          f"{int(W[j - 1])}, threshold {(20 * int(F[ONSET])) >> 3}")


if __name__ == "__main__":
    sys.exit(main())

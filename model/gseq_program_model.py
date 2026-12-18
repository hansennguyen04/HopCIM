#!/usr/bin/env python3
"""What cim_gseq computes from a program, as docs/NET5_DESIGN.md specifies it: reads tiles.hex, params.hex, desc.hex and net.hex (as written by
hopcim_flow.py --emit) and runs them on an input, record by record, with the hardware's arithmetic: the gather reads whole 64-bit ACT words (the
dense mode: words {r, w}; the general convolution mode: the byte addresses of the design note), each row tile is multiplied by its tile, the row
tiles accumulate, the result latch keeps LATCH bits, then bias, multiplier and right shift as TFLite (srdhm, rdbp), zero point and clamp.
Returns the ACT image every layer writes (bytes as stored, padded channels included). It knows nothing of the model file: a program that is
wrong for the model gives wrong outputs here, before any RTL.
  used by model/net5_reference.py and hopcim_flow.py --self-check"""
import os

import numpy as np

WORDS, BANK_BYTES = 2048, 2048 * 8


def hexwords(d, name):
    return np.array([int(v, 16) for v in open(os.path.join(d, name)).read().split()], "<u4")


def load(d):
    t = hexwords(d, "tiles.hex").view(np.int8).reshape(-1, 64, 16).astype(np.int64)
    p = hexwords(d, "params.hex").view("<i4").reshape(-1, 3).astype(np.int64)
    desc = hexwords(d, "desc.hex").reshape(-1, 8).astype(np.int64)
    net = hexwords(d, "net.hex").astype(np.int64)
    return dict(tiles=t, params=p, desc=desc, net=net)


def srdhm_hw(a, b):
    """The RTL's form of TFLite's SaturatingRoundingDoublingHighMul: (a x b + 2^30) >> 31, arithmetic shift (rtl/cim_gseq.sv, h4); equal to
    TFLite's nudge and truncating division for b >= 0, and saturation cannot occur (b < 2^31)."""
    return (a * b + (1 << 30)) >> 31


def rdbp(x, e):
    """RoundingDivideByPOT as the RTL writes it (rdbp in rtl/cim_gseq.sv)."""
    n = x + np.where(e == 0, 0, 1 << np.maximum(e - 1, 0)) - np.where((x < 0) & (e != 0), 1, 0)
    return np.where(e == 0, x, n >> e)


def field(v, lo, n):
    return (int(v) >> lo) & ((1 << n) - 1)


def s8(v):
    return v - 256 if v > 127 else v


def run(prog, x, latch=24, nops=None):
    """x: the network input as bytes (int8), one input (n,) or a batch (N, n). Returns [ACT image of layer k] for k < nops, each (N, bytes)
    for a batch, (bytes,) for one input."""
    T, P, D, net = prog["tiles"], prog["params"], prog["desc"], prog["net"]
    nops = int(net[0]) if nops is None else nops
    x = np.asarray(x, np.int64)
    one = x.ndim == 1
    x = x.reshape(1, -1) if one else x
    N = len(x)
    act = [np.zeros((N, BANK_BYTES), np.int64) for _ in range(3)]
    act[0][:, :x.shape[1]] = x
    out = []
    for k in range(nops):
        d = [int(v) for v in D[k]]
        src, dst, relu, R = field(d[0], 8, 2), field(d[0], 10, 2), field(d[0], 12, 1), field(d[0], 19, 4) | (field(d[6], 23, 2) << 4)
        zin, zout = s8(field(d[1], 8, 8)), s8(field(d[1], 16, 8))
        C, tbase, pbase, dense, gc = field(d[6], 1, 6), field(d[6], 7, 9), field(d[6], 16, 7) * 16, field(d[6], 0, 1), field(d[6], 25, 1)
        mem = act[src]
        lo = zout if relu else -128

        def finish(rows, c):                                  # rows: R arrays (N, 64) -> 16 results (N, 16) of column tile c
            acc = sum(rows[r] @ T[tbase + r * C + c] for r in range(R))
            acc = ((acc + (1 << (latch - 1))) % (1 << latch)) - (1 << (latch - 1))      # the result latch keeps `latch` bits
            e = pbase + 16 * c + np.arange(16)
            v = rdbp(srdhm_hw(acc + P[e, 0], P[e, 1]), P[e, 2]) + zout
            return np.clip(v, lo, 127)

        if dense:
            nw = (1, 2, 4, 8)[field(d[0], 4, 2)]
            rows = []
            for r in range(R):                                # words {r, w}: row tile r reads words 8 r .. 8 r + nw - 1
                v = np.zeros((N, 64), np.int64)
                v[:, :8 * nw] = mem[:, 64 * r:64 * r + 8 * nw] - zin
                rows.append(v)
            img = np.concatenate([finish(rows, c) for c in range(C)], 1)
        else:
            assert gc, "only the dense and general convolution modes are modelled"
            SX, SY, FY = d[2] & 0x3FFF, d[3] & 0x3FFF, d[4] & 0x3FFF
            w7 = d[7]
            ow, oh, taps, kw, mode = field(w7, 0, 6) + 1, field(w7, 6, 6) + 1, field(w7, 12, 6) + 1, field(w7, 18, 4) + 1, field(w7, 22, 3)
            byte = mode == 0
            wpp = 0 if byte else (1, 2, 4, 8)[mode - 1]
            bpp = 1 if byte else 8 * wpp
            nt = 64 if byte else 8 // wpp
            assert 8 << {15: 1, 31: 2, 63: 3}[field(d[0], 13, 6)] == 16 * C          # Cout padded to 16 C: the position's words
            img = np.zeros((N, oh * ow * 16 * C), np.int64)
            for oy in range(oh):
                for ox in range(ow):
                    rows = [np.zeros((N, 64), np.int64) for _ in range(R)]
                    for t in range(taps):
                        fy, fx = divmod(t, kw)
                        a = oy * SY + ox * SX + fy * FY + fx * bpp            # byte address of the tap's first byte
                        r, kk = divmod(t, nt)
                        if byte:
                            rows[r][:, kk] = mem[:, (a >> 3) * 8 + (a & 7)] - zin  # one lane of the word, chosen by the address
                        else:
                            assert a % 8 == 0
                            rows[r][:, kk * bpp:(kk + 1) * bpp] = mem[:, a:a + bpp] - zin
                    pi = oy * ow + ox
                    for c in range(C):
                        img[:, pi * 16 * C + 16 * c:pi * 16 * C + 16 * c + 16] = finish(rows, c)
        act[dst][:, :img.shape[1]] = img
        out.append(img[0].copy() if one else img.copy())
    return out

#!/usr/bin/env python3
"""HopCIM-AP held-out recordings (docs/HOPCIM_AP_GATES.md, "Held-out data"): a check right after each run, before the
next one is set up. It applies no gate and scores nothing; it reads only the run's integrity, its firmware and
bitstream, its length, and the hop-maximum levels that show whether the run's condition was met.
  ap_heldout_check.py [run name ...]       (default: every ap_s1..3 / ap_r1..3 in hopcim_recordings)
Run from hopcim/model with the planenest venv. The level checks are rough setup checks, not gates:
  - background = lower quartile of the hop maxima; speech peaks = their 99th percentile;
  - S2 (2 m): speech peaks clearly below S1's (0.5 m), at most 0.75 x;
  - quiet references: the spoken one = median background of the finished S1, S2 (70 if none yet); the room one = that
    of the finished R1, R2 (the spoken one if none yet). They are kept apart: a very quiet room (R2: 10) must not
    lower the bar for S3;
  - S3 and R3 (background sound): background at least the spoken reference (relaxed 2026-12-14 from 2 x the larger
    reference, after three S3 takes: quiet floors differ up to 3 x between days, so 2 x another day's floor was not a
    test of this run's sound; see docs/HOPCIM_AP_RESULTS.md);
  - R1 and R2 (quiet): background at most 2 x the spoken reference (no media playing)."""
import os
import sys

import numpy as np

import kwlog_analyse as ka

REC = os.environ.get("AP_REC") or os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../hopcim_recordings"))
BIT = "b7102d5dff2e7e7883dae7310a9295537007f8ea968bffb7d27e6c0085ab49d9"     # xheep_nexys_bscan_cim128k.bit (R6b)
ELF_S = "34ee2e595b2e420965fdfde792bb1b2cad70b9c0336042b96f6eb288e423446d"   # hopcim_kwlog_noaudio_r5_nexys.elf
ELF_R = "6836447015a4c8b14757adddd0cda0c0248b85b1b5c064bb372dbc51b9283bab"   # hopcim_kwlog_noaudio_nexys.elf
RUNS = ("ap_s1", "ap_s2", "ap_s3", "ap_r1", "ap_r2", "ap_r3")
MIN_H = dict(ap_r1=4.0, ap_r2=4.0, ap_r3=1.0)
QUIET_DEFAULT = 70.0                                   # first attempt and pilot runs: lower quartile 55-83


def levels(name):
    """None if the folder holds no recording (e.g. a run whose programming failed)."""
    path = os.path.join(REC, name)
    if not os.path.exists(os.path.join(path, "frames.bin")):
        return None
    r = ka.load(path)
    run_txt = open(os.path.join(path, "run.txt")).read() if os.path.exists(os.path.join(path, "run.txt")) else ""
    env = r["env"]
    bm = np.array([env[h] for h in sorted(env)], np.float64) if env else np.zeros(1)
    margin = None
    if r["prompts"] and env:
        # 2026-12-14: the loudest hop in the 2.5 s after each word prompt, against the loudest hop of 2.5-s windows
        # (sliding, step 0.2 s) inside the stretches where the speaker is silent; medians of both. The first version
        # (the run's 99th percentile over the silent median) measured music peaks, not keywords, under loud music.
        ph = [p["hop"] for p in r["prompts"]] + [len(bm)]
        kw, bg = [], []
        for i, p in enumerate(r["prompts"]):
            if p["kind"] != "quiet":
                kw.append(bm[ph[i]:ph[i] + 125].max())
            a0, b0 = ph[i] + (0 if p["kind"] == "quiet" else 125), ph[i + 1]
            bg += [bm[j:j + 125].max() for j in range(a0, b0 - 124, 10)]
        if kw and bg:
            margin = (float(np.median(bg)), float(20 * np.log10(np.median(kw) / max(np.median(bg), 1.0))), len(bg))
    return dict(r=r, run_txt=run_txt, margin=margin, bg=float(np.percentile(bm, 25)), peak=float(np.percentile(bm, 99)),
                hours=len(r["hop"]) * ka.HOP_S / 3600, hops=len(env),
                done=("end " in run_txt) and len(env) > 0 and not ka.integrity(r))   # usable as a reference


def main():
    names = sys.argv[1:] or [n for n in RUNS if os.path.isdir(os.path.join(REC, n))]
    if not names:
        print(f"no held-out run in {REC} yet")
        return 0
    L = {n: levels(n) for n in names}
    for n in [n for n in names if L[n] is None]:
        print(f"{n}: no recording in the folder (frames.bin missing) -> RECORD AGAIN")
    bad_any = any(L[n] is None for n in names)
    names = [n for n in names if L[n] is not None]
    for n in RUNS:                                      # references from runs not named on the command line
        if n not in L and os.path.isdir(os.path.join(REC, n)) and n in ("ap_s1", "ap_s2", "ap_r1", "ap_r2"):
            L[n] = levels(n)
    def ref(pair, default):
        q = [L[n]["bg"] for n in pair if L.get(n) and L[n]["done"]]
        return (float(np.median(q)) if q else default), bool(q)
    qs, have_s = ref(("ap_s1", "ap_s2"), QUIET_DEFAULT)
    qr, have_r = ref(("ap_r1", "ap_r2"), qs)
    qbg = qs
    print(f"quiet background: spoken {qs:.0f}" + ("" if have_s else " (default)") + f", room {qr:.0f}" +
          ("" if have_r else " (= spoken)") + f"; S3 and R3 need >= {qbg:.0f}")
    for n in names:
        x, r, prob = L[n], L[n]["r"], []
        prob += ka.integrity(r)
        elf = ELF_S if n.startswith("ap_s") else ELF_R
        if elf not in x["run_txt"]:
            prob.append("wrong firmware (see run.txt)")
        if BIT not in x["run_txt"]:
            prob.append("wrong bitstream (see run.txt)")
        if "end " not in x["run_txt"]:
            prob.append("the run did not finish (stopped or still running)")
        if n.startswith("ap_s") and len(r["prompts"]) != 65:
            prob.append(f"{len(r['prompts'])} prompts, not 65")
        if n in MIN_H and x["hours"] < MIN_H[n]:
            prob.append(f"{x['hours']:.2f} h, shorter than {MIN_H[n]:.0f} h")
        if n == "ap_s2":
            if L.get("ap_s1"):
                ratio = x["peak"] / L["ap_s1"]["peak"]
                if ratio > 0.75:
                    prob.append(f"speech peaks {ratio:.2f} x S1's: S2 looks closer than 2 m (expected <= 0.75 x)")
            else:
                prob.append("record S1 first: S2's distance is checked against it")
        if n in ("ap_s3", "ap_r3") and x["bg"] < qbg:
            prob.append(f"background {x['bg']:.0f} = {x['bg'] / qbg:.1f} x quiet: the background sound is too soft "
                        f"at the board (expected >= 1 x; move it closer or turn it up)")
        if n in ("ap_r1", "ap_r2") and x["bg"] > 2.0 * qs:
            prob.append(f"background {x['bg']:.0f} = {x['bg'] / qs:.1f} x quiet: something was playing")
        if x["margin"]:
            m = x["margin"]
            print(f"  {n}: loudest hop per 2.5 s, silent {m[0]:.0f} ({m[2]} windows); keywords {m[1]:.1f} dB above it")
        bad_any |= bool(prob)
        print(f"{n}: {x['hours'] * 60:.1f} min, {x['hops']} hops, background {x['bg']:.0f}, speech peaks "
              f"{x['peak']:.0f} -> " + ("OK" if not prob else "RECORD AGAIN: " + "; ".join(prob)))
    return 1 if bad_any else 0


if __name__ == "__main__":
    sys.exit(main())

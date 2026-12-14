#!/usr/bin/env python3
"""AP9 (docs/HOPCIM_AP_GATES.md): a board run of hopcim_kwlog_ap (AP_CTRL = 3, k = 1) on the use_cim_ap bitstream.
  ap9_check.py <run dir> [--json out.json]        (run from hopcim/model with the planenest venv)
Pass if the run is >= 10 minutes and:
  - integrity: a header, no bytes skipped, no frame lost on the board, no overrun, a hop maximum for every hop
    (from the 'M' level frames, or from the audio of a run with audio), a 'G' frame with every decision;
  - every decision's AP_F equals the tracker replayed from the logged hop maxima (hopcim_ap.tracker);
  - the launched decisions are exactly hopcim_ap.gate() on those maxima (no other decision, none missing), and at
    every decision AP_NSKIP_D = the skipped decisions before it and AUD_STATUS's count + AP_NSKIP_D = h - 48 (mod 2^16);
  - the logits equal the golden model (needs the audio: hopcim_kwlog_ap built with KWLOG_AUDIO = 1; a run without
    audio reports this check as not possible, and AP9 then cannot pass on it alone).
Also reported: the firmware's reports ('R') against the offline F20 + gate rule (hopcim_ap.events_for)."""
import json
import sys

import numpy as np

import hopcim_ap as ap
import kwlog_analyse as ka


def check(run):
    r = ka.load(run)
    res, problems = dict(run=run), []
    if r["head"] is None:
        problems.append("no header frame")
    if r["bad_bytes"]:
        problems.append(f"{r['bad_bytes']} bytes skipped")
    if r["end"] is not None and r["end"]["lost"]:
        problems.append(f"{r['end']['lost']} frames lost on the board")
    if np.any(r["ovr"]):
        problems.append("overrun flag set")
    hops = r["hop"]
    if len(hops) == 0:
        return dict(res, problems=problems + ["no decision"], AP9_pass=False)
    # hop maxima
    if r["audio"]:
        bmd = {h: int(v.max()) for h, v in r["audio"].items()}
    else:
        bmd = dict(r["env"])
    n = (max(bmd) + 1) if bmd else 0
    missing = [h for h in range(n) if h not in bmd]
    if missing:
        problems.append(f"{len(missing)} hops without a maximum (first {missing[:5]})")
    bm = np.array([bmd.get(h, -32768) for h in range(n)], np.int64)
    res["hops"] = int(n)
    res["minutes"] = n * ap.ee.HOP_S / 60
    # decisions up to the last hop with a maximum
    keep = hops < n
    hops, cnt, logits = hops[keep], r["cnt"][keep], r["logits"][keep]
    gate = {h: (f, nsd) for h, f, nsd in r["gate"]}
    no_g = [int(h) for h in hops if int(h) not in gate]
    if no_g:
        problems.append(f"{len(no_g)} decisions without a G frame")
    F = ap.tracker(bm)
    g = ap.gate(bm)                                   # decision hops 49 .. n - 1
    launched = set((49 + np.nonzero(g)[0]).tolist())
    got = set(int(h) for h in hops)
    extra, miss = sorted(got - launched), sorted(launched - got)
    nskip_before = np.cumsum(np.concatenate([[0], (~g).astype(np.int64)]))   # skips before decision index j
    bad_f = bad_nsd = bad_sum = 0
    for h, c in zip(hops.tolist(), cnt.tolist()):
        if h not in gate:
            continue
        f, nsd = gate[h]
        if f != int(F[h]):
            bad_f += 1
        if nsd != int(nskip_before[h - 49]) & 0xFFFF:
            bad_nsd += 1
        if (c + nsd) & 0xFFFF != (h - 48) & 0xFFFF:
            bad_sum += 1
    res.update(decisions=int(len(hops)), launched_expected=len(launched), extra=len(extra), missed=len(miss),
               ap_f_differ=bad_f, nskip_d_differ=bad_nsd, count_identity_differ=bad_sum,
               skips_expected=int((~g).sum()), launch_duty=float(g.mean()) if len(g) else None)
    if extra or miss:
        problems.append(f"launched decisions differ from hopcim_ap.gate(): {len(extra)} extra (first {extra[:5]}), "
                        f"{len(miss)} missing (first {miss[:5]})")
    if bad_f:
        problems.append(f"{bad_f} decisions with AP_F != the replayed tracker")
    if bad_nsd:
        problems.append(f"{bad_nsd} decisions with AP_NSKIP_D != the skips before them")
    if bad_sum:
        problems.append(f"{bad_sum} decisions with count + AP_NSKIP_D != h - 48")
    # golden logits (audio only)
    if r["audio"]:
        gold = ka.golden(r, run)
        idx = hops - ka.FIRST_DECISION_HOP
        ok = idx < len(gold)
        dif = np.any(gold[idx[ok]] != logits[ok], axis=1)
        res["golden"] = dict(checked=int(ok.sum()), differ=int(dif.sum()))
        if dif.any():
            problems.append(f"{int(dif.sum())} decisions' logits differ from the golden model")
    else:
        res["golden"] = "not possible: the run has no audio (build hopcim_kwlog_ap with KWLOG_AUDIO = 1)"
    # the firmware's reports against the offline F20 + gate rule (reported)
    L = np.zeros((max(n - 49, 0), 12), np.int64)
    L[hops - 49] = logits
    z = dict(logits=L, bm=bm)
    off = set(ap.events_for("F20", z, g)[0][0])
    fw = set((int(h), int(c)) for h, c in r["reports"] if h < n)
    res["reports"] = dict(firmware=len(fw), offline=len(off), equal=fw == off)
    if res["minutes"] < 10:
        problems.append(f"run of {res['minutes']:.1f} min, < 10")
    res["problems"] = problems
    res["AP9_pass"] = (not problems) and isinstance(res["golden"], dict)
    return res


def main():
    args = sys.argv[1:]
    jpath = None
    if "--json" in args:
        i = args.index("--json")
        jpath, args = args[i + 1], args[:i] + args[i + 2:]
    res = check(args[0])
    print(json.dumps(res, indent=1, default=float))
    if jpath:
        json.dump(res, open(jpath, "w"), indent=1, default=float)
    return 0 if res["AP9_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())

"""Score AP5, AP6, AP7 and AP10 on the six held-out recordings, in one go (HOPCIM_AP_GATES.md, Order 2 and 6).

Uses the frozen scorers in hopcim_ap.py unchanged:
  score_spoken(S1-S3)                -> AP6, AP10
  score_room(R1, R2; background R3)  -> AP7, and the quiet-room launch duties that price AP5
AP5 is priced "with the measured size": AP_GE is set to AP4's 2,430 gate equivalents at run time (the frozen
1,500 is also reported). Also reported, outside the pass/fail: each run alone, the trials where the gate changed
F20's outcome, and the extra S3 take ap_s3_loud (post hoc, never part of AP6).
Run with: ~/venvs/planenest/bin/python ap_score_heldout.py [--json ap_heldout_result.json]
"""
import json
import os
import sys

import numpy as np

import hopcim_ap as h
import kwlog_analyse as ka

REC = os.environ.get("AP_REC", os.path.expanduser("~/APlus_Project/hopcim_recordings"))
SPOKEN = ["ap_s1", "ap_s2", "ap_s3"]
QUIET, BACKGROUND = ["ap_r1", "ap_r2"], ["ap_r3"]
EXTRA = ["ap_s3_loud"]
AP_GE_MEASURED = 2430.0


def p(n):
    return os.path.join(REC, n)


def changed_trials(n):
    """Trials where F20 with the gate scores differently from F20 without it (2 correct, 1 wrong/alarm, 0 none)."""
    r, z, _ = h._kwrun(p(n))
    tr = ka.trials_of(r)
    a = ka.score(h._events("F20", z, False)[0][0], tr)["per_trial"]
    b = ka.score(h._events("F20", z, True)[0][0], tr)["per_trial"]
    bm = np.asarray(z["bm"])
    g, thr = h.gate(bm), h.threshold(bm)
    out = []
    for j, (t, x, y) in enumerate(zip(tr, a, b)):
        if x != y:
            s, e = t["start"], t["end"]
            gi = slice(max(s - 49, 0), max(e - 49, 0))
            out.append(dict(run=n, trial=j, kind=t["kind"], word=t["word"], no_gate=x, gate=y,
                            peak_hop_max=int(bm[s:e].max()), threshold=[int(thr[s:e].min()), int(thr[s:e].max())],
                            gate_open=f"{int(g[gi].sum())}/{len(g[gi])}"))
    return out


def main():
    res = {}
    res["spoken"] = h.score_spoken([p(n) for n in SPOKEN])
    res["spoken_per_run"] = {n: h.score_spoken([p(n)]) for n in SPOKEN}
    res["spoken_changed_trials"] = [t for n in SPOKEN for t in changed_trials(n)]
    res["spoken_extra"] = {n: h.score_spoken([p(n)]) for n in EXTRA if os.path.isdir(p(n))}
    res["room_frozen_size"] = h.score_room([p(n) for n in QUIET], [p(n) for n in BACKGROUND])
    res["room_per_run"] = {n: h.score_room([p(n)]) for n in QUIET + BACKGROUND}
    frozen = h.AP_GE
    h.AP_GE = AP_GE_MEASURED
    try:
        res["room_measured_size"] = h.score_room([p(n) for n in QUIET], [p(n) for n in BACKGROUND])
    finally:
        h.AP_GE = frozen
    m, s = res["room_measured_size"], res["spoken"]
    res["verdict"] = dict(AP5=m["AP5_model_pricing"], AP5_frozen_size=res["room_frozen_size"]["AP5_model_pricing"],
                          AP6=s["AP6_pass"], AP7=m["AP7"], AP7_pass=m["AP7_pass"], AP10=s["AP10"])

    a, b = s["scores"]["F20"], s["scores"]["F20 + gate"]
    print(f"AP6  F20 correct {a['correct']:.1f} -> gate {b['correct']:.1f} (limit {a['correct'] - a['n_kw'] / 100:.1f}); "
          f"alarms {a['other_alarm'] + a['quiet_alarm']:.1f} -> {b['other_alarm'] + b['quiet_alarm']:.1f} "
          f"(limit {a['other_alarm'] + a['quiet_alarm'] + 1:.1f}) -> {'PASS' if s['AP6_pass'] else 'FAIL'}")
    for n, r in res["spoken_per_run"].items():
        print(f"     {n}: " + ", ".join(f"{k} {v['correct']:.2f}/{v['n_kw']} alarms {v['other_alarm'] + v['quiet_alarm']:.2f}"
                                       for k, v in r["scores"].items()))
    for t in res["spoken_changed_trials"]:
        print(f"     changed: {t}")
    for n, r in res["spoken_extra"].items():
        print(f"     extra {n}: " + ", ".join(f"{k} {v['correct']:.2f}/{v['n_kw']} alarms {v['other_alarm'] + v['quiet_alarm']:.2f}"
                                             for k, v in r["scores"].items()))
    print(f"AP10 {s['AP10']}")
    for d, ok in m["AP7"].items():
        t0, t1 = m["table"][d]["all"], m["table"][d + " + gate"]["all"]
        print(f"AP7  {d}: reports {t0['reports_per_hour'] * t0['hours']:.1f} -> gate {t1['reports_per_hour'] * t1['hours']:.1f} "
              f"over {t0['hours']:.2f} h -> {'PASS' if ok else 'FAIL'}")
    for n, r in res["room_per_run"].items():
        i = r["runs"][0]
        print(f"     {n}: {i['hours']:.2f} h, gate duty {i['F20 launch duty']:.3f} (per hour {[round(x, 3) for x in i['F20 launch duty per hour']]}), "
              + ", ".join(f"{k} {v['quiet']['reports_per_hour']:.2f}/h" for k, v in r["table"].items()))
    for label, rr in (("measured 2,430 GE", m), ("frozen 1,500 GE", res["room_frozen_size"])):
        q = rr["duty_room_mean"]["quiet"]["F20 + gate"]
        print(f"AP5  ({label}) mean quiet duty {q:.4f}: {rr['AP5_model_pricing']}")
        for kind in ("quiet", "background"):
            for v in ("baseline", "4.096 MHz clock"):
                x = rr["price"][kind][v]
                print(f"     {kind:10s} {v:16s} U today {x['u_today']:.2f}  D4-AP20 {x['AP20']:.2f} ({x['AP20'] / x['u_today']:.3f} x)"
                      f"  D4-APU {x['APU']:.2f} ({x['APU'] / x['u_today']:.3f} x)")
    if "--json" in sys.argv:
        json.dump(res, open(sys.argv[sys.argv.index("--json") + 1], "w"), indent=1, default=float)


if __name__ == "__main__":
    main()

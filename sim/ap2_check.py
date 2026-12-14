#!/usr/bin/env python3
"""AP2 (docs/HOPCIM_AP_GATES.md): the RTL counters of a run with the power domains on equal the prediction exactly.
  python3 sim/ap2_check.py <run with domains (AP_CTRL[1] = 1)> <run of the same stimulus with AP_CTRL[1] = 0>
Both logs come from a bench built with tb/energy_counters.sv (EC=1), which prints APFE / APSEQ / APHOP records and the
EC ap counters. The requests are the stimulus (hop ends, CPU gos); everything else is predicted from the D4-timing run
and the frozen rules, and compared:
  - every front-end and sequencer start is W cycles after its request (each unit's domain is off at its request), or,
    for a CPU go that D4 holds h cycles behind a busy unit, max(W, h) cycles after it: the wake runs during the hold.
    (Correction of the frozen rule, docs/HOPCIM_AP_GATES.md / hopcim_ap.WAKES, which assumed no start is held; found
    on tb_cim_seq's held gos, reported in docs/HOPCIM_AP_RESULTS.md. The live path never holds a start.)
  - a launched network starts W cycles after the window path's end (PD_ACT, PD_DWU), a network-only run's with its go;
  - every run's start -> done equals the D4-timing run's, + W for a launched network after a window path;
  - every live hop's cycles = the D4-timing hop's + hopcim_ap.wake_cycles(its kind);
  - launches and skips equal; each domain's on-cycles = sum of (release - request) over its on intervals, and its wakes
    = requests that find it off: PD_FE request -> front-end done, PD_SEQ request -> sequencer done, PD_ACT/PD_DWU window
    path end (or a network-only go) -> sequencer done, PD_CIM from a front-end or sequencer request that finds it off to
    the first cycle with neither unit busy nor requested (replayed on the predicted busy and request intervals)."""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "model"))
import hopcim_ap as ap  # noqa: E402

W = ap.W_WAKE


def parse(path):
    fe, sq, hop, ec = [], [], [], {}
    for line in open(path):
        t = line.split()
        if not t:
            continue
        if t[0] == "APFE":
            fe.append(tuple(int(x) for x in t[1:5]))
        elif t[0] == "APSEQ":
            sq.append(tuple(int(x) for x in t[1:10]))
        elif t[0] == "APHOP":
            hop.append(tuple(int(x) for x in t[1:4]))
        elif t[0] == "EC" and t[1] == "ap":
            ec[t[2]] = int(t[3])
    return fe, sq, hop, ec


def check(dom_path, d4_path):
    fe, sq, hop, ec = parse(dom_path)
    fe0, sq0, hop0, ec0 = parse(d4_path)
    err = []

    def bad(msg):
        if len(err) < 12:
            print("  MISMATCH", msg)
        err.append(msg)

    if len(fe) != len(fe0) or len(sq) != len(sq0) or len(hop) != len(hop0):
        bad(f"run counts differ: FE {len(fe)}/{len(fe0)}, SEQ {len(sq)}/{len(sq0)}, hops {len(hop)}/{len(hop0)}")
        return err
    # D4 timing: every unit starts in its request's cycle, the network at the window path's end
    held = []
    for i, (rq, st, dn, dm) in enumerate(fe0):
        if st != rq:
            held.append(f"FE run {i}: {st - rq}")
    for i, r in enumerate(sq0):
        rq, st, wp, ns, dn, la, sk, cpu, dm = r
        if st != rq:
            held.append(f"SEQ run {i}: {st - rq}")
        if la and wp and ns != wp:
            bad(f"D4 SEQ run {i}: network {ns - wp} cycles after the window path")
    # predicted timeline of the domain run (requests from the domain run: they are the stimulus)
    fe_busy, sq_busy, reqs = [], [], []
    on_p = {"fe": 0, "seq": 0, "act_dwu": 0, "cim": 0}
    wk_p = {"fe": 0, "seq": 0, "act_dwu": 0, "cim": 0}
    for i, ((rq, st, dn, dm), (rq0, st0, dn0, _)) in enumerate(zip(fe, fe0)):
        w = max(W if dm else 0, st0 - rq0)               # AP_CTRL[1] = 0: at its request; a D4 hold overlaps the wake
        if st - rq != w:
            bad(f"FE run {i}: start {st - rq} cycles after the request, predicted {w}")
        if dn - st != dn0 - st0:
            bad(f"FE run {i}: {dn - st} cycles start -> done, predicted {dn0 - st0}")
        if not dm:
            continue
        p_st, p_dn = rq + w, rq + w + (dn0 - st0)
        fe_busy.append((p_st + 1, p_dn))                 # busy from the cycle after the start to the done cycle
        reqs.append((rq, p_st))                          # requested from the request to the start
        on_p["fe"] += p_dn - rq
        wk_p["fe"] += 1
    for i, (r, r0) in enumerate(zip(sq, sq0)):
        rq, st, wp, ns, dn, la, sk, cpu, dm = r
        rq0, st0, wp0, ns0, dn0, la0, sk0, cpu0, _ = r0
        if (la, sk, cpu) != (la0, sk0, cpu0):
            bad(f"SEQ run {i}: launched/skipped/cpu {(la, sk, cpu)}, D4 timing {(la0, sk0, cpu0)}")
        w = W if dm else 0
        net_wait = w if (la0 and wp0) else 0
        w_st = max(w, st0 - rq0)                         # a D4 hold overlaps the wake
        if st - rq != w_st:
            bad(f"SEQ run {i}: start {st - rq} cycles after the request, predicted {w_st}")
        if la and wp and ns - wp != w:
            bad(f"SEQ run {i}: network {ns - wp} cycles after the window path, predicted {w}")
        if la and not wp and ns != st:
            bad(f"SEQ run {i}: network-only run, network {ns - st} cycles after the start")
        if dn - st != (dn0 - st0) + net_wait:
            bad(f"SEQ run {i}: {dn - st} cycles start -> done, predicted {(dn0 - st0) + net_wait}")
        if not dm:
            continue
        p_st = rq + w_st
        p_dn = p_st + (dn0 - st0) + net_wait
        sq_busy.append((p_st + 1, p_dn - 1))             # run: the cycle after the start .. the cycle before done
        reqs.append((rq, p_st))
        on_p["seq"] += p_dn - rq
        wk_p["seq"] += 1
        if la0:
            p_wp = p_st + (wp0 - st0) if wp0 else rq     # network-only: requested with the go
            on_p["act_dwu"] += p_dn - p_wp
            wk_p["act_dwu"] += 1
    # PD_CIM: replay on the predicted intervals
    ev = {}
    for a, b in fe_busy + sq_busy + reqs:
        if b >= a:
            ev[a] = ev.get(a, 0) + 1
            ev[b + 1] = ev.get(b + 1, 0) - 1
    starts = sorted(r for r, _ in reqs)
    level, on, t_on, si = 0, False, 0, 0
    for t in sorted(set(ev) | set(starts)):
        level += ev.get(t, 0)
        if not on and t in set(starts):
            on, t_on = True, t
            wk_p["cim"] += 1
        if on and level == 0:                            # first cycle with neither busy nor requested: released
            on_p["cim"] += t - t_on
            on = False
    for d in ("fe", "cim", "seq", "act_dwu"):
        if ec.get(f"on_{d}") != on_p[d]:
            bad(f"PD {d} on-cycles {ec.get(f'on_{d}')}, predicted {on_p[d]}")
        if ec.get(f"wakes_{d}") != wk_p[d]:
            bad(f"PD {d} wakes {ec.get(f'wakes_{d}')}, predicted {wk_p[d]}")
    for k in ("launches", "skips"):
        if ec.get(k) != ec0.get(k):
            bad(f"{k} {ec.get(k)}, D4 timing {ec0.get(k)}")
    # live hops: D4's cycles + the wakes of the hop's kind
    live = [r for r in sq0 if not r[7]]                   # live runs are always with the bench's AP_CTRL
    for i, ((h, a, b), (h0, a0, b0)) in enumerate(zip(hop, hop0)):
        if h != h0:
            bad(f"hop record {i}: hop {h} vs {h0}")
            continue
        r = live[i] if i < len(live) else None
        kind = "live hop 0" if h == 0 else ("live launched" if (r and r[5]) else "live hop")
        if (b - a) != (b0 - a0) + ap.wake_cycles(kind):
            bad(f"hop {h} ({kind}): {b - a} cycles, predicted {b0 - a0} + {ap.wake_cycles(kind)}")
    n_hop_kinds = {}
    for i, (h, a, b) in enumerate(hop):
        r = live[i] if i < len(live) else None
        kind = "live hop 0" if h == 0 else ("live launched" if (r and r[5]) else "live hop")
        n_hop_kinds[kind] = n_hop_kinds.get(kind, 0) + 1
    worst = max((b - a for _, a, b in hop), default=0)
    if held:
        print(f"  starts that D4 holds behind a busy unit (cycles): {', '.join(held)}")
    print(f"  {len(fe)} front-end runs, {len(sq)} sequencer runs ({sum(r[5] for r in sq)} with a network, "
          f"{sum(r[6] for r in sq)} skipped, {sum(r[7] for r in sq)} CPU-started), {len(hop)} live hops {n_hop_kinds}; "
          f"worst hop {worst} cycles")
    print("  counters: " + ", ".join(f"{d} on {ec.get('on_' + d)} / wakes {ec.get('wakes_' + d)}"
                                     for d in ("fe", "cim", "seq", "act_dwu"))
          + f"; launches {ec.get('launches')}, skips {ec.get('skips')}, clock-enabled cycles {ec.get('ce_cycles')} "
          f"of {ec.get('enabled_cycles')}")
    return err


if __name__ == "__main__":
    e = check(sys.argv[1], sys.argv[2])
    print("AP2 PASS: every counter equals the prediction" if not e else f"AP2 FAIL: {len(e)} differences")
    sys.exit(0 if not e else 1)

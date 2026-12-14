"""Domains-only HopCIM-AP (AP_CTRL = 2: power domains on, level gate off), priced with the frozen model.

Decided by the student on 2026-12-14, after AP5-AP7 and AP10 were scored, as the default candidate. This is a model
estimate [E] outside the frozen gates; it uses hopcim_ap.power() unchanged, with AP4's measured size.
With the gate off every scheduled decision is launched, so the power is power(c, k, duty = 1.0, "ap"), and the
outputs equal D4's bit for bit (AP1: 4,890 clips and tb_cim_mic at k = 1, 2, 4 with AP_CTRL = 2, PD_SIM).
Run with: ~/venvs/planenest/bin/python ap_domains_only.py [--json ap_domains_only.json]
"""
import json
import sys

import dwswap as dw
import hopcim_ap as h

AP_GE_MEASURED = 2430.0
QUIET_DUTY = 0.2183853150638259        # mean of R1 and R2 (ap_heldout_result.json), for the gated comparison


def main():
    h.AP_GE = AP_GE_MEASURED
    pr = dw.Pricing(dict(total=dw.S_RTL_TOTAL, counts={}, words={}))
    out = {}
    print(f"{'variant':28s} {'U today':>8s} {'CE only':>8s} {'dom k=16':>9s} {'ratio':>6s} {'dom k=2':>8s} {'dom k=1':>8s}"
          f" {'gate k=16 @0.218':>17s}")
    for vname, _ in pr.variants:
        c = h._setup(vname)
        u = h.power(c, 16, 1.0, "d4")
        row = dict(u_today=u, ce_only_k16=h.power(c, 16, 1.0, "ce"),
                   domains_k16=h.power(c, 16, 1.0, "ap"), domains_k2=h.power(c, 2, 1.0, "ap"),
                   domains_k1=h.power(c, 1, 1.0, "ap"), gated_k16_quiet=h.power(c, 16, QUIET_DUTY, "ap"),
                   d4_k1=h.power(c, 1, 1.0, "d4"), d4_k2=h.power(c, 2, 1.0, "d4"))
        row["ratio_k16"] = row["domains_k16"] / u
        out[vname] = row
        print(f"{vname:28s} {u:8.2f} {row['ce_only_k16']:8.2f} {row['domains_k16']:9.2f} {row['ratio_k16']:6.3f}"
              f" {row['domains_k2']:8.2f} {row['domains_k1']:8.2f} {row['gated_k16_quiet']:17.2f}")
    if "--json" in sys.argv:
        json.dump(out, open(sys.argv[sys.argv.index("--json") + 1], "w"), indent=1)


if __name__ == "__main__":
    main()

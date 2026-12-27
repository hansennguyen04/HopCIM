#!/usr/bin/env python3
"""Gate V13 (docs/nor/NOR2_GATES.md): power of the digital NOR-flash HopCIM, version 2 (the partner's PIM-array model with
SECDED ECC), next to the original's D4 and domains-only figures. A copy of version 1's model/nor_energy.py (gate N12) with the
sensed bits changed: a page read senses 266 bits (256 data, 10 ECC), a store read 72 bits (64 data, 8 ECC). ECC encoder and
decoder logic energy is not in the 28-nm model: not modelled. Labels: [M] counted in RTL simulation on this branch, [E] HopCIM's 28-nm energy model (model/energy_est.py,
model/dwu.py, unchanged), [A] the flash assumptions of docs/gap/norflash/digital_bounds.py (P1).

Method. The original D4 figure (model/dwu.py R5, 27.96 uW at U) is recomputed from the branch's own activity counts
(model/energy_counts_cim_d4.log, written by sim/run_energy_counts.sh cim 5 1 d4 on this branch; they must equal the
original's). In that model the "CIM array" term is the macro's digital multiply-and-add periphery, which the flash
version keeps unchanged, and "tile select" is the SRAM wordline and bitline term of reading a tile in a macro of G
tiles, which flash sensing replaces. So, for the flash version:
  - remove: "tile select" energy (network, front-end, window path), the DW store's SRAM read energy and leakage, and
    the weight cells' SRAM leakage (flash cells hold their charge with no supply) [E];
  - add: sensing, measured page reads [M] x sensed bits x 0.068..0.30 pJ per bit [A]; nothing for flash periphery leakage,
    high-voltage generation or ECC logic (not modelled: unknown, a lower bound on that side).
Usage: python3 model/nor2_energy.py   (writes model/nor2_energy.json and prints the table; logs to model/nor2_energy.log)
"""
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dwswap as dw          # noqa: E402
import dwu                   # noqa: E402
import energy_est as ee      # noqa: E402

E_BIT = (0.068, 0.30)        # pJ per sensed bit [A], docs/gap/norflash/digital_bounds.py P1
BITS_ENGINE = 266            # one page read of an engine array: 256 data bits + 9 check bits + 1 parity bit
BITS_STORE = 72              # one read of the DW store: 64 data bits + 7 check bits + 1 parity bit (56 data bits used)
READS_PER_PASS = 32          # 4 arrays x 8 pages (a tile)
ND, NHOPS = 101, 150         # decisions and hops of the energy-count run (tb_cim_mic, divider 5, k = 1)


def counts(path):
    c = {}
    for line in open(path):
        m = re.match(r"EC (\S+) (\S+) (\d+)", line)
        if m:
            c[f"{m[1]}.{m[2]}"] = int(m[3])
        m = re.match(r"nor_flash (\d+): (\d+) page reads, (\d+) program operations", line)
        if m:
            c[f"nor{m[1]}.senses"] = int(m[2])
    return c


def main():
    log = []
    out = lambda s: (print(s), log.append(s))
    br = counts(os.path.join(HERE, "energy_counts_cim_d4.log"))
    res = {}
    # 1. the branch's activity counts equal the original's (the original's log is in the baseline commit)
    import subprocess
    orig = subprocess.run(["git", "-C", HERE, "show", "50aff35:model/energy_counts_cim_d4.log"], capture_output=True,
                          text=True, check=True).stdout
    oc = {}
    for line in orig.splitlines():
        m = re.match(r"EC (\S+) (\S+) (\d+)", line)
        if m:
            oc[f"{m[1]}.{m[2]}"] = int(m[3])
    common = sorted(set(oc) & set(br))
    diff = [k for k in common if br[k] != oc[k]]
    only = sorted(k for k in br if k not in oc and not k.startswith("nor"))
    idle = {"fe.st0", "seq.ws0"}                    # idle-state cycles: the run is longer by the flash's weight loading
    res["counts_equal"] = set(diff) <= idle
    res["counts_diff"] = {k: [oc[k], br[k]] for k in diff}
    out(f"activity counts [M]: {len(common) - len(diff)} of {len(common)} counters in both logs equal to the original's "
        f"(50aff35); different: {', '.join(f'{k} {oc[k]} -> {br[k]}' for k in diff) or 'none'} (idle-state cycles only: "
        f"{'yes' if res['counts_equal'] else 'NO'}); only in the branch's log (counters added after the original's run): "
        f"{len(only)} ap.* counters")
    # the branch's engine passes, by tile: network (b9 on tiles 8..68) and the always-on part (front-end, window path)
    pas = {k: v for k, v in br.items() if k.startswith("engine.pass_t")}
    n_pass = sum(pas.values())
    net_pass = sum(v for k, v in pas.items() if re.match(r"engine\.pass_t(\d+)_b9$", k) and int(re.match(r"engine\.pass_t(\d+)", k)[1]) >= 8)
    sen_e, sen_s = br["nor0.senses"], br["nor1.senses"]
    res["page_reads"] = dict(engine=sen_e, engine_per_pass=sen_e / n_pass, store=sen_s, engine_passes=n_pass,
                             network_passes_per_inference=net_pass / ND, store_reads_per_inference=sen_s / ND)
    out(f"page reads [M]: engine {sen_e} for {n_pass} passes ({sen_e / n_pass:g} per pass); network {net_pass / ND:g} passes "
        f"= {READS_PER_PASS * net_pass / ND:g} page reads per inference; DW store {sen_s} ({sen_s / ND:g} per inference)")
    hop_senses = (sen_e - READS_PER_PASS * net_pass) / NHOPS        # front-end and window path, per hop
    net_senses = READS_PER_PASS * net_pass / ND
    # 2. the original's D4 power, recomputed by model/dwu.py from the branch's counts
    import io
    import contextlib
    with contextlib.redirect_stdout(io.StringIO()):
        r = dwu.rtl(out=lambda *a: None)
    d4_u, d4_40 = r["R5"]["D4_U"], r["R5"]["D4_40"]
    eD, lD = r["parts"]["energy_D4_pJ"], r["parts"]["leak_D4_uW"]
    out(f"D4 from the branch's counts [E]: {d4_u:.2f} uW at U, {d4_40:.2f} at 40 ms (original 27.96 and 50.28); "
        f"network {sum(eD.values()) / 1000:.1f} nJ, leakage {sum(lD.values()):.2f} uW")
    pr = dw.Pricing(dict(total=dw.S_RTL_TOTAL, counts={}, words={}))
    m = pr.model(dict(pr.variants)["baseline"])
    fe_sel = m.frame("cim")["tile select"]                          # pJ per hop
    wp_sel = m.rows_per_hop() * m.select_pj("dct")                  # pJ per hop
    store_leak = m.sram_uw("params", dwu.STORE_WORDS * dwu.STORE_W)
    rows = {}
    for name, k in (("U (one decision per 320 ms)", dw.K_U), ("40 ms", dw.K_40)):
        base = d4_u if k == dw.K_U else d4_40
        rate_net = 1 / (ee.HOP_S * k)
        removed_dyn = ((eD["tile select"] + eD["store reads"]) * rate_net + (fe_sel + wp_sel) / ee.HOP_S) * 1e-6
        removed_leak = lD["weight cells"] + store_leak
        bits_per_s = (net_senses * rate_net + hop_senses / ee.HOP_S) * BITS_ENGINE + sen_s / ND * rate_net * BITS_STORE
        sense = [bits_per_s * e * 1e-6 for e in E_BIT]
        nor = [base - removed_dyn - removed_leak + s for s in sense]
        rows[name] = dict(original=base, removed_dynamic=removed_dyn, removed_leakage=removed_leak, sensing=sense, nor=nor,
                          ratio=[x / base for x in nor], sensed_bits_per_s=bits_per_s)
        out(f"{name}: original D4 {base:.2f} uW [E]; minus SRAM tile select and store reads {removed_dyn:.3f} [E], minus weight "
            f"and store cell leakage {removed_leak:.3f} [E]; plus sensing {sense[0]:.2f}..{sense[1]:.2f} [A] "
            f"({bits_per_s / 1e6:.1f} Mbit/s sensed [M]) -> NOR {nor[0]:.2f}..{nor[1]:.2f} uW ({nor[0] / base:.2f}..{nor[1] / base:.2f} x)")
    # per-inference sensing energy (the gate's prediction: 1.45..6.39 uJ for the engine's 80,032 page reads)
    e_inf = [(net_senses * BITS_ENGINE + sen_s / ND * BITS_STORE) * e * 1e-6 for e in E_BIT]
    res["sensing_uJ_per_inference"] = e_inf
    e_eng = [net_senses * BITS_ENGINE * e * 1e-6 for e in E_BIT]
    res["engine_sensing_uJ_per_inference"] = e_eng
    out(f"sensing per inference [M] x [A]: {net_senses:g} engine page reads x {BITS_ENGINE} bits + {sen_s / ND:g} store reads x "
        f"{BITS_STORE} bits -> {e_inf[0]:.2f}..{e_inf[1]:.2f} uJ; the engine alone {e_eng[0]:.2f}..{e_eng[1]:.2f} uJ (gate "
        f"prediction 1.45..6.39 uJ), against the whole network's {sum(eD.values()) / 1e6:.3f} uJ [E] in the original")
    # domains-only HopCIM-AP (model/ap_domains_only.log: 13.63 at U with k = 16 from the same counts; 13.58 in the
    # gate text from model/hopcim_ap_predict.log): the same removals and additions, on top of it
    ap = json.load(open(os.path.join(HERE, "ap_domains_only.json")))["baseline"]
    ap_u = next((v for kk, v in ap.items() if "dom" in kk and "16" in kk), None) if isinstance(ap, dict) else None
    if ap_u is not None:
        u = rows["U (one decision per 320 ms)"]
        apn = [ap_u - u["removed_dynamic"] - u["removed_leakage"] + s for s in u["sensing"]]
        rows["AP domains-only at U"] = dict(original=ap_u, nor=apn, ratio=[x / ap_u for x in apn])
        out(f"HopCIM-AP domains-only at U: original {ap_u:.2f} uW [E] -> NOR {apn[0]:.2f}..{apn[1]:.2f} uW [E]+[A] "
            f"({apn[0] / ap_u:.2f}..{apn[1] / ap_u:.2f} x); the weight cells, which AP keeps powered, need no supply in flash")
    res["power_uW"] = rows
    res["components"] = dict(fe_tile_select_pJ_per_hop=fe_sel, window_tile_select_pJ_per_hop=wp_sel,
                             network_tile_select_pJ=eD["tile select"], store_reads_pJ=eD["store reads"],
                             weight_cell_leak_uW=lD["weight cells"], store_leak_uW=store_leak,
                             hop_senses=hop_senses, network_senses=net_senses)
    with open(os.path.join(HERE, "nor2_energy.json"), "w") as f:
        json.dump(res, f, indent=1, default=float)
    with open(os.path.join(HERE, "nor2_energy.log"), "w") as f:
        f.write("\n".join(log) + "\n")


if __name__ == "__main__":
    main()

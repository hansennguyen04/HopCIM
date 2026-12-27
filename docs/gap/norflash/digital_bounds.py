#!/usr/bin/env python3
"""Back-of-envelope bounds [A] for DIGITAL NOR-flash CIM against HopCIM (DIGITAL_NOR_REVIEW.md).

Standard library only. Every input is either measured on HopCIM's RTL [M], from HopCIM's 28-nm energy
model [E], read off Hu et al. 2023 (Micromachines 14:1175) [P], or an assumption stated here [A].
Nothing here is a measurement of a flash chip.
"""
from math import ceil

# ---- HopCIM, measured on the RTL [M]: model/energy_counts_cim_d4.log (150 hops, 101 decisions) ----------
NET_PASSES = 2501                     # per inference: conv1 500, pointwise 2000, FC 1 (252,601 / 101)
NET_BITS = 9                          # input width b of every network pass
FE_PASSES_HOP = 10640 / 149           # front-end CIM passes per hop (FFT 1, FFT 3, mel, DCT; 149 hops)
FE_BITCYC_HOP = 175184 / 149          # front-end bit-cycles per hop (sum of passes x b)
TILE_BITS = 64 * 16 * 8               # one tile: 64 rows x 16 int8 columns
TILES_NET, TILES_FE = 21, 8           # resident tiles after the DWU (29)
HOPS_PER_DEC = 16                     # U: one decision every 16 hops = 320 ms
NET_CYC, LONGEST, HOP_CYC = 67788, 72505, 81920
F_CLK = 4.096e6

# ---- HopCIM energy model [E] (docs/DWU_RESULTS.md R5, docs/HOPCIM_AP_RESULTS.md) ------------------------
E_ARRAY, E_SELECT, E_NET = 94.9e-9, 91.3e-9, 1013.2e-9    # J per inference
P_AP_U, P_D4_U, L_WCELL = 13.58, 27.96, 2.472              # uW at U; weight-cell leakage of 29 tiles
T_DEC = 0.320
GE_PER_FF = 6                                               # the energy model's rule

# ---- the paper [P]: Hu et al. 2023, Table 2, Fig. 10, Sec. 5-6 -------------------------------------------
SA_PER_READ, BITS_PER_LUT = 128, 8
T_READ = 10.9e-9                      # s, 1024-cell bitline (Table 2)
I_CONT = (5.708e-6, 17.17e-6)         # A per SA, continuous read mode, second cycle (Fig. 10)
I_FIRST = 25.2e-6                     # A per SA, average single read (Table 2)
P_ACC, P_DEC = 63.55e-6, 30.37e-6     # W, accumulator and CCLUTM decoder (Sec. 6)
VDD = 1.1                             # [A] not stated in the paper; 40-nm core nominal
CLAIM_TOPSW = {"Micromachines 2023 (peak, SA mask)": 75.18, "TVLSI 2023 (same group, 'up to')": 39.9}

line = "-" * 100
print(line); print("P1  The paper's energy, rebuilt from its own sense-amplifier currents [A]"); print(line)
e_sa = [i * VDD * T_READ for i in I_CONT] + [I_FIRST * VDD * T_READ]
print(f"  energy per SA read: {e_sa[0]*1e15:.0f}-{e_sa[1]*1e15:.0f} fJ (continuous mode), "
      f"{e_sa[2]*1e15:.0f} fJ (single read), at an assumed {VDD} V")
macs_per_read = SA_PER_READ // BITS_PER_LUT          # 16 LUT outputs = 16 4b x 4b MACs
e_dig = (P_ACC + P_DEC) * T_READ
for mask, tag in ((1.0, "no SA mask"), (1 - 0.4485, "SA mask, 44.85 % zero weights")):
    lo = (SA_PER_READ * e_sa[0] * mask + e_dig) / macs_per_read
    hi = (SA_PER_READ * e_sa[1] * mask + e_dig) / macs_per_read
    print(f"  {tag:32s}: {lo*1e12:.2f}-{hi*1e12:.2f} pJ per 4b MAC = "
          f"{2/hi/1e12:.1f}-{2/lo/1e12:.1f} TOPS/W (2 ops per MAC)")
for k, v in CLAIM_TOPSW.items():
    print(f"  reported {k}: {v} TOPS/W = {2/v/1e12*1e15:.1f} fJ per 4b MAC")
lo_m = (SA_PER_READ * e_sa[0] * (1 - 0.4485) + e_dig) / macs_per_read
hi_m = (SA_PER_READ * e_sa[1] + e_dig) / macs_per_read
gaps = [x / (2 / v / 1e12) for v in CLAIM_TOPSW.values() for x in (lo_m, hi_m)]
print(f"  -> the reported figures are {min(gaps):.0f}-{max(gaps):.0f}x above this rebuild; the paper states neither VDD nor how")
print("     operations are counted (e.g. skipped zero inputs), so the gap is unexplained, not disproved.")

print(line); print("P2  Energy per 1b x 1b product, a rough normalisation across precisions"); print(line)
macs_hop = NET_PASSES * 64 * 16                       # MAC slots per inference
print(f"  HopCIM [E], 28 nm: array {E_ARRAY/(NET_PASSES*TILE_BITS*NET_BITS)*1e15:.2f} fJ, "
      f"array + select {(E_ARRAY+E_SELECT)/(NET_PASSES*TILE_BITS*NET_BITS)*1e15:.2f} fJ "
      f"({(E_ARRAY+E_SELECT)/macs_hop*1e15:.1f} fJ per 8b x 9b MAC)")
for k, v in CLAIM_TOPSW.items():
    print(f"  paper as reported, 40 nm, {k}: {2/v/1e12/16*1e15:.2f} fJ")
lo = (SA_PER_READ * e_sa[0] * 0.5515 + e_dig) / macs_per_read / 16
hi = (SA_PER_READ * e_sa[1] + e_dig) / macs_per_read / 16
print(f"  paper rebuilt (P1): {lo*1e15:.0f}-{hi*1e15:.0f} fJ")

# ---- per-bit sensing energy used below [A]: the paper's SA (P1) up to a product eFlash read --------------
E_BIT = (0.068e-12, 0.30e-12)         # J per sensed bit; 0.22 pJ/bit is Renesas' published eFlash read
def rng(n_bits, per=1.0):
    return n_bits * E_BIT[0] * per, n_bits * E_BIT[1] * per

print(line); print("P3  Weight bits that must be SENSED, per integration style (HopCIM's own pass counts [M])"); print(line)
styles = {
    "A  in-array AND (input bit on the wordline, one sense per weight bit per input bit)":
        (NET_PASSES * TILE_BITS * NET_BITS, FE_BITCYC_HOP * TILE_BITS),
    "B  in-array LUT (paper style, 4-bit input chunks: 3 chunks x 12-bit products per MAC)":
        (NET_PASSES * 64 * 16 * 3 * 12, FE_PASSES_HOP * 64 * 16 * ceil(20 / 4) * 12),
    "C  read the tile into a latch once per pass, compute with HopCIM's logic":
        (NET_PASSES * TILE_BITS, FE_PASSES_HOP * TILE_BITS),
    "D  read each tile once per inference/hop into a small SRAM tile buffer":
        (TILES_NET * TILE_BITS, TILES_FE * TILE_BITS),
    "E  reload all 29 tiles once per decision (previous review, Q3)":
        ((TILES_NET + TILES_FE) * TILE_BITS, 0),
}
print(f"  {'style':86s} {'Mbit/inf':>9s} {'Mbit/dec':>9s} {'uJ/dec':>12s} {'uW at U':>12s} {'x AP total':>11s}")
res = {}
for k, (net, fe) in styles.items():
    dec = net + HOPS_PER_DEC * fe
    e = rng(dec)
    p = (e[0] / T_DEC * 1e6, e[1] / T_DEC * 1e6)
    res[k[0]] = (net, dec, e, p)
    print(f"  {k:86s} {net/1e6:9.2f} {dec/1e6:9.2f} {e[0]*1e6:5.2f}-{e[1]*1e6:6.2f} "
          f"{p[0]:5.2f}-{p[1]:6.2f} {p[0]/P_AP_U:5.2f}-{p[1]/P_AP_U:5.2f}")
print("  (B's front end assumes 4-bit chunks of its 14-22-bit inputs, about 5 chunks; A-C exclude decoders,")
print("   wordline drivers and the flash macro's standby, so they are lower bounds on the flash side)")
netA = res["A"][0]                                   # network only, per inference
for skip in (0.5, 0.9):
    e = rng(netA * (1 - skip))
    print(f"  A, network only, {skip:.0%} of input bits skipped as zero: {e[0]*1e6:.2f}-{e[1]*1e6:.2f} uJ per inference = "
          f"{e[0]/(E_ARRAY+E_SELECT):.0f}-{e[1]/(E_ARRAY+E_SELECT):.0f}x HopCIM's array + select")
print("  (D and E count sensing only; the SRAM writes and bus transfer of the previous review's Q3 come on top)")

print(line); print("P4  What the flash can save: weight-cell leakage [E]"); print(line)
print(f"  ceiling: {L_WCELL:.2f} uW = {L_WCELL/P_AP_U:.1%} of domains-only {P_AP_U} uW, {L_WCELL/P_D4_U:.1%} of D4")
d = res["D"][3]
keep = 4 / 29 * L_WCELL
print(f"  D keeps a 4-tile SRAM buffer ({keep:.2f} uW leakage) and reads {res['D'][1]/1e6:.2f} Mbit per decision "
      f"({d[0]:.2f}-{d[1]:.2f} uW):")
print(f"     net saving at most {L_WCELL-keep-d[1]:.2f}-{L_WCELL-keep-d[0]:.2f} uW "
      f"({(L_WCELL-keep-d[1])/P_AP_U:.1%}-{(L_WCELL-keep-d[0])/P_AP_U:.1%} of {P_AP_U} uW), before the flash "
      f"macro's own standby and wake power")
c = res["C"][3]
print(f"  C costs {c[0]:.1f}-{c[1]:.1f} uW of sensing to save {L_WCELL:.2f} uW of leakage: a net loss")

print(line); print("P5  Timing: does the network still fit in a hop? [A]"); print(line)
for w in (128, 512, 1024, 2048, 4096, 8192):
    per_tile = ceil(TILE_BITS / w)
    serial = NET_PASSES * per_tile
    overlap = NET_PASSES * max(0, per_tile - NET_BITS)          # double-buffered latch, reads hidden behind D = 9
    print(f"  C with {w:5d} bits read per {1e9/F_CLK:.0f}-ns cycle: +{serial:7d} cycles serial "
          f"(longest run {LONGEST+serial:7d} of {HOP_CYC}: {'fits' if LONGEST+serial <= HOP_CYC else 'MISSES'}), "
          f"+{overlap:6d} with a double-buffered latch")
print(f"  a {TILE_BITS}-bit latch = {TILE_BITS*GE_PER_FF:,} GE ({2*TILE_BITS*GE_PER_FF:,} double-buffered) at "
      f"{GE_PER_FF} GE per flip-flop; the DWU is 12,414 GE")

print(line); print("P6  Bit-exactness becomes a rate: sensed-bit errors per year at an ASSUMED raw error rate [A]"); print(line)
dec_per_year = 365 * 24 * 3600 / T_DEC
for k in ("A", "C", "D"):
    n = res[k][1] * dec_per_year
    print(f"  style {k}: {n:.2e} sensed bits per year -> " +
          ", ".join(f"BER {b:.0e}: {n*b:,.1f}" for b in (1e-15, 1e-12, 1e-9)))
print("  (no published raw BER for SLC NOR read inside a CIM array was found; ECC can cover C, D and E,")
print("   whose reads are stored words, but not A, whose sensed bits are products)")

print(line); print("P7  Area: the most the weight cells could give back [E]"); print(line)
bits = (TILES_NET + TILES_FE) * TILE_BITS
print(f"  {bits:,} weight bits x 0.177 um^2 = {bits*0.177e-6:.3f} mm^2: the saving if a flash cell took no area")
print(f"  style B's 4-entry LUT stores 48 bits per 8-bit weight (6x): {bits*6/1e6:.2f} Mbit")

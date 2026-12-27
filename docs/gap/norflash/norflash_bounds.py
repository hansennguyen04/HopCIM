"""Back-of-envelope bounds for the NOR-flash review (NORFLASH_REVIEW.md). Everything here is [E] or an
assumption stated in the line that uses it; nothing is measured. HopCIM inputs come from
model/hopcim_ap.py (domains-only at U, baseline variant) and docs/DWU_RESULTS.md."""
import math

# ---- HopCIM, from the energy model (baseline variant, decision every 16 hops = 320 ms) -----------------
P_AP_U = 13.58          # uW, domains-only (AP_CTRL=2) at U, model/hopcim_ap.py power(c, 16, 1.0, "ap")
P_D4_U = 27.96          # uW, the default design D4 at U (DWU_RESULTS R5)
L_WCELL = 2.472         # uW, weight cells of the 29 CIM tiles (CACTI 10.4 pW/bit), never gated today
TILES = 29
BITS = TILES * 64 * 16 * 8                       # 237,568 weight bits
DWU_STORE_BITS = 512 * 56                        # 28,672 bits of depthwise weights (in "other SRAM")
PW_PER_BIT = L_WCELL / BITS * 1e6                # pW per bit used by the model
E_NET = 1013.2e-9                                # J per inference (D4)
E_ARRAY, E_SELECT = 94.9e-9, 91.3e-9             # J per inference: CIM array, tile select
T_DEC = 0.320                                    # s between decisions at U
F_CLK = 4.096e6                                  # Hz, lowest real-time clock
HOP_CYC = 81920

print(f"weight bits {BITS:,} (+ DWU store {DWU_STORE_BITS:,}); model leakage {PW_PER_BIT:.1f} pW/bit")
print(f"Q1 weight-cell leakage share at U: {L_WCELL:.2f} of {P_AP_U:.2f} uW domains-only = {L_WCELL/P_AP_U:.1%}; "
      f"of D4 {P_D4_U:.2f} uW = {L_WCELL/P_D4_U:.1%}")
dwu = DWU_STORE_BITS * PW_PER_BIT * 1e-6
print(f"   with the DWU weight store too: {L_WCELL+dwu:.2f} uW = {(L_WCELL+dwu)/P_AP_U:.1%}")
for name, pw in (("silicon 28nm FD-SOI, 7.4 pW/bit", 7.4), ("SRAM retention mode, 10x lower (assumed)", PW_PER_BIT / 10),
                 ("SRAM retention mode, 3x lower (assumed)", PW_PER_BIT / 3)):
    l = BITS * pw * 1e-6
    print(f"   if SRAM weights leak at {name}: {l:.2f} uW = {l/P_AP_U:.1%} of domains-only")

# ---- Q2 Amdahl on the array: even a free analog array -----------------------------------------------
p_arr = (E_ARRAY + E_SELECT) / T_DEC * 1e6
print(f"Q2 CIM array + tile select at U: {p_arr:.2f} uW = {p_arr/P_AP_U:.1%} of domains-only "
      f"({(E_ARRAY+E_SELECT)/E_NET:.0%} of one inference)")

# ---- Q3 reload instead of retention (SRAM powered off, weights copied back from a non-volatile store) --
WORDS = BITS // 32
for cpw in (3, 6):
    c = WORDS * cpw
    print(f"Q3 reload {WORDS:,} OBI words at {cpw} cycles/word (assumed): {c:,} cycles = {c/F_CLK*1e3:.1f} ms "
          f"= {c/HOP_CYC:.2f} hop")
for e_bit in (0.5e-12, 2e-12, 5e-12):     # J per bit moved: flash read + bus + SRAM write + CPU (assumed range)
    e = BITS * e_bit
    print(f"   reload energy at {e_bit*1e12:.1f} pJ/bit: {e*1e9:.0f} nJ; break-even idle time vs keeping "
          f"{L_WCELL:.2f} uW: {e/(L_WCELL*1e-6)*1e3:.0f} ms; per decision at U: {e/T_DEC*1e6:.2f} uW")

# ---- Q4 exact (bit-exact) analog readout: error per column read --------------------------------------
# SLC cells, k rows on per read, read noise std = sigma * I_on * sqrt(k) (worst case all on); a read is wrong
# when the noise exceeds half a step. P = erfc(z / sqrt 2), z = 0.5 / (sigma sqrt k).
PASSES = 500 + 2000 + 1                     # CIM passes per DS-CNN inference after the DWU (conv1, pointwise, fc)
def reads(k):                               # column reads per inference, 16 int8 columns -> 128 bit columns, 9 input bits
    return PASSES * 16 * 8 * 9 * (64 // k)
inf_year = 365 * 24 * 3600 / T_DEC
for k in (8, 64):
    n = reads(k)
    line = []
    for s in (0.01, 0.02, 0.05):
        z = 0.5 / (s * math.sqrt(k))
        p = math.erfc(z / math.sqrt(2))
        line.append(f"sigma {s:.0%}: P/read {p:.1e}, wrong reads/inference {p*n:.1e}")
    print(f"Q4 k={k} rows: {n/1e6:.1f} M column reads per inference ({n*inf_year:.1e}/year at U); " + "; ".join(line))
    zneed = math.sqrt(2) * 8.3                   # P/read ~1e-16 needs z ~ 8.2
    print(f"   sigma needed for < 1 wrong read per year: {0.5/(math.sqrt(k)*8.2):.2%}")

# ---- Q5 ADC energy of an exact bit-sliced readout (Walden figure of merit, assumed 0.5-2 fJ/step) ------
for k, bits in ((8, 4), (64, 7)):
    n = reads(k)
    for fom in (0.5e-15, 2e-15):
        e = n * fom * 2 ** bits
        print(f"Q5 k={k}, {bits}-bit ADC, FoM {fom*1e15:.1f} fJ/step: {e*1e9:.0f} nJ per inference "
              f"= {e/(E_ARRAY+E_SELECT):.1f}x HopCIM's array + tile select, {e/E_NET:.2f}x a whole inference")

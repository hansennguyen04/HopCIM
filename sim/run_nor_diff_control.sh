#!/usr/bin/env bash
# Control for gate N3 on the sequencer bench (docs/nor/NOR_RESULTS.md): the baseline (git archive 50aff35) with ONE
# change, its weight block RAM starting at all ones (what unprogrammed flash reads) instead of Verilator's zero, must
# give a trace identical to the NOR-flash branch's. Run after sim/run_nor_diff.sh seq_d4. Appends to sim/logs/nor_diff.log.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
source "$HOME/APlus_Project/planenest/hw/xheep_env.sh" >/dev/null
PKG="$HOME/APlus_Project/planenest/hw/x-heep/hw/core-v-mini-mcu/include/xheep_obi_pkg.sv"
W="${NOR_WORK:-$HOME/APlus_Project/nor_work}"; T="$W/ctl_base1"; d="$W/ctl1_seq_d4"
[ -s "$W/nor_seq_d4/trace.txt" ] || { echo "run sim/run_nor_diff.sh seq_d4 first"; exit 1; }
rm -rf "$T" "$d"; mkdir -p "$T" "$d"; git -C "$ROOT" archive 50aff35 | tar -x -C "$T"
python3 - "$T/rtl/cim_engine.sv" <<'PY'
import sys
p = sys.argv[1]; s = open(p).read()
old = "      (* ram_style = \"block\" *) logic [31:0] mem [TILES*8];\n"
assert s.count(old) == 1
s = s.replace(old, old + "      initial for (int i = 0; i < int'(TILES*8); i++) mem[i] = '1;   // CONTROL: unwritten words read all ones\n")
open(p, "w").write(s)
PY
verilator --binary --timing -Wno-fatal -j 4 -O2 --top-module tb_cim_seq -GDED=0 -GS=1 -GB1=0 -GDWU=4 -GAP=0 -GAPC=0 -Mdir "$d/obj" \
  -MAKEFLAGS "OBJCACHE=" -I"$T/rtl" -I"$T/tb" "$PKG" "$T"/rtl/{cim_engine,cim_fe,mfcc_ded,cim_log2fix16,cim_seq,pdm_dec,cim_audio,cim_endpoint}.sv \
  "$T/tb/tb_cim_seq.sv" "$ROOT/tb/nor_trace.sv" > "$d/build.log" 2>&1 || { tail -20 "$d/build.log"; exit 1; }
(cd "$T" && "$d/obj/Vtb_cim_seq" "+NOR_TRACE=$d/trace.txt" > "$d/run.log" 2>&1)
if grep -q "^PASS" "$d/run.log" && cmp -s "$d/trace.txt" "$W/nor_seq_d4/trace.txt"; then
  echo "seq_d4 control: the baseline with all-ones unwritten weights gives a trace IDENTICAL to the branch ($(wc -l < "$d/trace.txt") lines, sha256 $(sha256sum < "$d/trace.txt" | cut -c1-16))" | tee -a "$ROOT/sim/logs/nor_diff.log"
else echo "seq_d4 control: DIFFERENT" | tee -a "$ROOT/sim/logs/nor_diff.log"; exit 1; fi
# analysis of the N3 difference itself (baseline 50aff35 against the branch, both as in sim/run_nor_diff.sh): which results
# differ, on which tiles, and whether every other line (P, D, L) is identical. R lines follow the P lines in issue order.
python3 - "$W/base_seq_d4/trace.txt" "$W/nor_seq_d4/trace.txt" <<'PY' | tee -a "$ROOT/sim/logs/nor_diff.log"
import sys
def load(f):
    p, r, rc, other = [], [], [], []
    for ln in open(f):
        k = ln.split()
        if k[0] == "P": p.append(k[2])
        if k[0] == "R": r.append(" ".join(k[2:])); rc.append(k[1])
        else: other.append(ln)
    return p, r, rc, other
pa, ra, ca, oa = load(sys.argv[1]); pb, rb, cb, ob = load(sys.argv[2])
diff = [i for i in range(min(len(ra), len(rb))) if ra[i] != rb[i]]
tiles = sorted({pa[i] for i in diff}, key=int)
print(f"seq_d4 analysis: {len(diff)} of {len(ra)} results differ, all on tiles {tiles}; "
      f"every result at the same cycle: {'yes' if ca == cb else 'NO'}; "
      f"P, D and L lines {'identical' if oa == ob and len(ra) == len(rb) else 'DIFFERENT'}")
PY

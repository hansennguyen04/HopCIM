#!/usr/bin/env bash
# Anomaly detection on cim_gseq's dense mode (docs/AD_GATES.md). Vectors: ~/venvs/kwsgate/bin/python model/gen_ad_vectors.py
#   run_ad_tb.sh          AD1, AD3: every layer of 20 windows, cycles per layer
#   run_ad_tb.sh all      AD2 too: all 48,608 real and 2,000 stress windows, checked by sim/ad_check.py against the frozen SHA-256 values
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
source "$HOME/APlus_Project/planenest/hw/xheep_env.sh" >/dev/null
PKG="$HOME/APlus_Project/planenest/hw/x-heep/hw/core-v-mini-mcu/include/xheep_obi_pkg.sv"
RTLD="${RTLD:-$ROOT/rtl}"; OBJ="${OBJ:-$ROOT/sim/obj_ad}"; LOG="${LOG:-$ROOT/sim/logs/ad_tb.log}"; ALL="${ALLD:-$ROOT/sim/ad_all_vec}"
RTL=(); for m in nor_flash cim_engine cim_fe mfcc_ded cim_log2fix16 cim_seq pdm_dec cim_audio cim_gseq cim_endpoint; do RTL+=("$RTLD/$m.sv"); done
cd "$ROOT"
verilator --lint-only -Wall -I"$RTLD" -GTILES=272 -GSEQ_S=1 -GSEQ_DWU=4 -GSEQ_NET2=1 -GSEQ_DENSE=1 "$PKG" "${RTL[@]}" --top-module cim_endpoint > "$OBJ.lint.log" 2>&1 || { cat "$OBJ.lint.log"; exit 1; }
verilator --binary --timing -Wno-fatal -j 8 -O2 --top-module tb_cim_ad -Mdir "$OBJ" -MAKEFLAGS "OBJCACHE=" -I"$RTLD" "$PKG" "${RTL[@]}" "$ROOT/tb/tb_cim_ad.sv" > "$OBJ.build.log" 2>&1 \
  || { tail -30 "$OBJ.build.log"; exit 1; }
"$OBJ/Vtb_cim_ad" | tee "$LOG"; grep -q "^PASS" "$LOG"
[ "${1:-}" = all ] || exit 0
for d in "$ALL"/*/; do ( "$OBJ/Vtb_cim_ad" +VDIR="${d%/}" +NWIN="$(cat "$d/n")" > "$d/run.log" 2>&1 ) & done; wait
grep -h "^AD2" "$ALL"/*/run.log | sort | uniq -c | tee -a "$LOG"
python3 "$ROOT/sim/ad_check.py" "$ALL" | tee -a "$LOG"; grep -q "^AD2 PASS" "$LOG"

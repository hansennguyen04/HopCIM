#!/usr/bin/env bash
# Investigation of gate N8 (h), the single-sense flip (docs/nor/NOR_RESULTS.md §1): a copy of the branch in
# ~/APlus_Project/nor_work/flipdbg builds the microphone bench (cim 15 1 d4) with tb/nor_flipdbg.sv bound into the engine,
# and runs it with one flipped sense (FV=1) and with 40 (FV=40) of word 64 (tile 8, row group 0), sub-array 0, bit 7.
# Writes sim/logs/nor_flipdbg.log.
set -uo pipefail
B="$(cd "$(dirname "$0")/.." && pwd)"; W="$HOME/APlus_Project/nor_work/flipdbg"
rm -rf "$W"; mkdir -p "$W"; cp -a "$B/rtl" "$B/tb" "$B/model" "$W/"; cd "$W"
source "$HOME/APlus_Project/planenest/hw/xheep_env.sh" >/dev/null
PKG="$HOME/APlus_Project/planenest/hw/x-heep/hw/core-v-mini-mcu/include/xheep_obi_pkg.sv"; R="$W/rtl"
verilator --binary --timing -Wno-fatal -j 2 -O2 --top-module tb_cim_mic -GDED=0 -GCLKDIV=15 -GNET_K=1 -GS=1 -GB1=0 -GDWU=4 -GAP=0 -GAPC=0 \
  -Mdir obj -MAKEFLAGS "OBJCACHE=" -I"$R" -I"$W/tb" "$PKG" "$R"/{nor_flash,cim_engine,cim_fe,mfcc_ded,cim_log2fix16,cim_seq,pdm_dec,cim_audio,cim_endpoint}.sv \
  tb/tb_cim_mic.sv tb/nor_flipdbg.sv > build.log 2>&1 || { tail -20 build.log; exit 1; }
F="+NOR0_FI=2 +NOR0_FA=64 +NOR0_FS=0 +NOR0_FB=7"
./obj/Vtb_cim_mic $F +NOR0_FV=1 > run_fv1.log 2>&1 & ./obj/Vtb_cim_mic $F +NOR0_FV=40 > run_fv40.log 2>&1 & wait
{ echo "N8 (h) single-flip investigation, $(date -u +%FT%TZ); bench tb_cim_mic cim 15 1 d4 with tb/nor_flipdbg.sv bound"
  echo "== $F +NOR0_FV=1 (one flipped sense)"; grep -E "FLIPDBG|^RESULT|^PASS|^FAIL" run_fv1.log
  echo "== the same with FV=40 (the next 40 senses of the word flipped)"; grep -E "FLIPDBG|^RESULT|^PASS|^FAIL" run_fv40.log
  echo "summary: inputs met by the 40 flipped senses: $(grep -c 'input row 0 = 0 ' run_fv40.log) zero, $(grep FLIPDBG run_fv40.log | grep -vc 'input row 0 = 0 ') non-zero"
} > "$B/sim/logs/nor_flipdbg.log"

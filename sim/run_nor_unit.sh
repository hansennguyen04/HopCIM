#!/usr/bin/env bash
# NOR-flash branch, version 2 (docs/nor/NOR2_GATES.md): gate V2, the flash model's unit bench (tb/tb_nor_flash.sv) with
# its fault plusargs, and the same bench built with +define+NOR_VOLATILE (negative control: its retention check must
# fail); gate V8, the engine bench (tb/tb_cim_engine.sv, every input width) with the flash read latency L = 1, 2, 3, 4.
# Writes sim/logs/nor2_unit.log. (Version 1's script and log: commit 53cd055.)
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
source "$HOME/APlus_Project/planenest/hw/xheep_env.sh" >/dev/null
LOG="$ROOT/sim/logs/nor2_unit.log"; : > "$LOG"; FAILED=0
PA="+NOR_FAIL_OK"
for iv in 34:2 35:4 36:5; do i=${iv%:*}; v=${iv#*:}; PA="$PA +NOR${i}_FI=3 +NOR${i}_FA=3 +NOR${i}_FS=1 +NOR${i}_FB=7 +NOR${i}_FV=$v"; done
PA="$PA +NOR37_FI=2 +NOR37_FA=6 +NOR37_FS=2 +NOR37_FB=9 +NOR37_FV=2"
PA="$PA +NOR38_FI=4 +NOR38_FA=1 +NOR38_FS=3 +NOR38_FB=200 +NOR39_FI=4 +NOR39_FA=1 +NOR39_FS=3 +NOR39_FB=200 +NOR39_FB2=201"
PA="$PA +NOR40_FI=1 +NOR40_FA=2 +NOR40_FS=0 +NOR40_FB=4 +NOR40_FV=0"
verilator --lint-only -Wall "$ROOT/rtl/nor_flash.sv" --top-module nor_flash || FAILED=1
for v in nv vol; do
  D=(); [ $v = vol ] && D=(+define+NOR_VOLATILE)
  verilator --binary --timing -Wno-fatal -j 4 -O2 --top-module tb_nor_flash -Mdir "$ROOT/sim/obj_nor2_unit_$v" -MAKEFLAGS "OBJCACHE=" \
    ${D[@]+"${D[@]}"} "$ROOT/rtl/nor_flash.sv" "$ROOT/tb/tb_nor_flash.sv" > "$ROOT/sim/logs/build_nor2_unit_$v.log" 2>&1 \
    || { tail -20 "$ROOT/sim/logs/build_nor2_unit_$v.log"; exit 1; }
  echo "== flash unit bench, $v" | tee -a "$LOG"
  "$ROOT/sim/obj_nor2_unit_$v/Vtb_nor_flash" $PA | grep -v "^- \|^\s*$" | tee -a "$LOG" > "$ROOT/sim/logs/nor2_unit_$v.out"
done
if grep -q "^PASS" "$ROOT/sim/logs/nor2_unit_nv.out"; then echo "V2 (a)-(g) and fault models: PASS" | tee -a "$LOG"; else echo "V2: FAIL" | tee -a "$LOG"; FAILED=1; fi
if grep -q "^FAIL: RETENTION" "$ROOT/sim/logs/nor2_unit_vol.out"; then
  echo "negative control (NOR_VOLATILE): the retention check fails, as it must: PASS" | tee -a "$LOG"
else echo "negative control (NOR_VOLATILE): the retention check did not fail: FAIL" | tee -a "$LOG"; FAILED=1; fi
for sc in 1 2 3 4; do
  verilator --binary --timing -Wno-fatal -j 4 -O2 --top-module tb_cim_engine -GSC=$sc -Mdir "$ROOT/sim/obj_nor2_engine_L$sc" -MAKEFLAGS "OBJCACHE=" \
    "$ROOT/rtl/nor_flash.sv" "$ROOT/rtl/cim_engine.sv" "$ROOT/tb/tb_cim_engine.sv" > "$ROOT/sim/logs/build_nor2_engine_L$sc.log" 2>&1 \
    || { tail -20 "$ROOT/sim/logs/build_nor2_engine_L$sc.log"; exit 1; }
  out=$("$ROOT/sim/obj_nor2_engine_L$sc/Vtb_cim_engine" 2>&1 | grep -E "^RESULT|^NOR|^PASS|^FAIL|cim_engine:")
  echo "== engine bench, L = $sc (read $((244 * sc)) ns at 244.141 ns: done at t0 + D + $((sc + 4)), next start at t0 + D + $((sc - 1)))" | tee -a "$LOG"; echo "$out" | tee -a "$LOG"
  { echo "$out" | grep -q "^PASS" && ! echo "$out" | grep -q "cim_engine:"; } || FAILED=1
done
[ "$FAILED" = 0 ] && echo "V2 and V8: PASS" | tee -a "$LOG" || { echo "V2 and V8: FAIL" | tee -a "$LOG"; exit 1; }

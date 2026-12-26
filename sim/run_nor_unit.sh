#!/usr/bin/env bash
# NOR-flash branch, gate N7 (docs/nor/NOR_GATES.md): the flash macro's unit bench (tb/tb_nor_flash.sv) with its fault
# plusargs, the same bench built with +define+NOR_VOLATILE (negative control: its retention check must fail), and the
# engine bench (tb/tb_cim_engine.sv, every input width) with SENSE_CYC = 1, 2, 3, 4. Writes sim/logs/nor_unit.log.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
source "$HOME/APlus_Project/planenest/hw/xheep_env.sh" >/dev/null
LOG="$ROOT/sim/logs/nor_unit.log"; : > "$LOG"; FAILED=0
PA="+NOR_FAIL_OK +NOR21_FI=3 +NOR21_FA=3 +NOR21_FS=1 +NOR21_FB=7 +NOR21_FV=2 +NOR22_FI=3 +NOR22_FA=3 +NOR22_FS=1 +NOR22_FB=7 +NOR22_FV=4"
PA="$PA +NOR23_FI=3 +NOR23_FA=3 +NOR23_FS=1 +NOR23_FB=7 +NOR23_FV=5 +NOR24_FI=1 +NOR24_FA=2 +NOR24_FS=0 +NOR24_FB=4 +NOR24_FV=0"
PA="$PA +NOR25_FI=2 +NOR25_FA=6 +NOR25_FS=2 +NOR25_FB=9 +NOR25_FV=2 +NOR26_FI=4 +NOR26_FA=1 +NOR26_FS=3 +NOR26_FB=0"
verilator --lint-only -Wall "$ROOT/rtl/nor_flash.sv" --top-module nor_flash || FAILED=1
for v in nv vol; do
  D=(); [ $v = vol ] && D=(+define+NOR_VOLATILE)
  verilator --binary --timing -Wno-fatal -j 4 -O2 --top-module tb_nor_flash -Mdir "$ROOT/sim/obj_nor_unit_$v" -MAKEFLAGS "OBJCACHE=" \
    ${D[@]+"${D[@]}"} "$ROOT/rtl/nor_flash.sv" "$ROOT/tb/tb_nor_flash.sv" > "$ROOT/sim/logs/build_nor_unit_$v.log" 2>&1 \
    || { tail -20 "$ROOT/sim/logs/build_nor_unit_$v.log"; exit 1; }
  echo "== flash unit bench, $v" | tee -a "$LOG"
  "$ROOT/sim/obj_nor_unit_$v/Vtb_nor_flash" $PA | grep -v "^- \|^\s*$" | tee -a "$LOG" > "$ROOT/sim/logs/nor_unit_$v.out"
done
if grep -q "^PASS" "$ROOT/sim/logs/nor_unit_nv.out"; then echo "N7 (a)-(d) and fault models: PASS" | tee -a "$LOG"; else echo "N7 (a)-(d): FAIL" | tee -a "$LOG"; FAILED=1; fi
if grep -q "^FAIL: RETENTION" "$ROOT/sim/logs/nor_unit_vol.out" && [ "$(grep -c '^FAIL:' "$ROOT/sim/logs/nor_unit_vol.out")" -ge 1 ]; then
  echo "negative control (NOR_VOLATILE): the retention check fails, as it must: PASS" | tee -a "$LOG"
else echo "negative control (NOR_VOLATILE): the retention check did not fail: FAIL" | tee -a "$LOG"; FAILED=1; fi
for sc in 1 2 3 4; do
  verilator --binary --timing -Wno-fatal -j 4 -O2 --top-module tb_cim_engine -GSC=$sc -Mdir "$ROOT/sim/obj_nor_engine_sc$sc" -MAKEFLAGS "OBJCACHE=" \
    "$ROOT/rtl/nor_flash.sv" "$ROOT/rtl/cim_engine.sv" "$ROOT/tb/tb_cim_engine.sv" > "$ROOT/sim/logs/build_nor_engine_sc$sc.log" 2>&1 \
    || { tail -20 "$ROOT/sim/logs/build_nor_engine_sc$sc.log"; exit 1; }
  out=$("$ROOT/sim/obj_nor_engine_sc$sc/Vtb_cim_engine" | grep -E "^RESULT|^NOR|^PASS|^FAIL")
  echo "== engine bench, SENSE_CYC = $sc (done at t0 + D + $((sc + 4)), next start at t0 + D + $((sc - 1)))" | tee -a "$LOG"; echo "$out" | tee -a "$LOG"
  echo "$out" | grep -q "^PASS" || FAILED=1
done
[ "$FAILED" = 0 ] && echo "N7: PASS" | tee -a "$LOG" || { echo "N7: FAIL" | tee -a "$LOG"; exit 1; }

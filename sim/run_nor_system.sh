#!/usr/bin/env bash
# Gate N8 (docs/nor/NOR_GATES.md) on copies of this tree in $NOR_WORK (default ~/APlus_Project/nor_work), so that the
# branch's own logs and objects are not touched. Writes sim/logs/nor_system.log.
#  (g) retention: the HopCIM-AP power-domain benches with the flash arrays in the switched domains (PD_CIM, PD_DWU)
#      must pass, with power events reaching both arrays; negative control: the same in a copy whose rtl/nor_flash.sv starts
#      with `define NOR_VOLATILE (the cells scrambled at every power event) must FAIL.
#  (h) faults in the microphone bench (D4, 101 decisions): a bit flipped on every sense of a used weight (conv1 tile 8)
#      and of a used DW-store word must FAIL; the same flip in a programmed but unused tile (12, a depthwise tile the
#      engine never reads with the unit) must PASS; a flip on one sense only of the used conv1 word must FAIL; a stuck cell
#      (both values) at the used conv1 bit: the value that differs from the programmed bit must FAIL.
# At most two benches run at a time.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
W="${NOR_WORK:-$HOME/APlus_Project/nor_work}"; LOG="$ROOT/sim/logs/nor_system.log"
mk() { rm -rf "$W/$1"; mkdir -p "$W/$1"; (cd "$ROOT" && tar -c --exclude='./sim/obj_*' --exclude='./.git' --exclude='./sim/bin' --exclude='./sim/work_*' --exclude='./sim/*_all_vec' --exclude='./sim/*_mut' . ) | tar -x -C "$W/$1"; }
mk n8 && mk n8vol
sed -i '1i `define NOR_VOLATILE   // N8 negative control only (this copy): the cells are scrambled at every power event' "$W/n8vol/rtl/nor_flash.sv"
echo "N8, $(date -u +%FT%TZ), branch $(git -C "$ROOT" rev-parse --short HEAD) + worktree" | tee "$LOG"
FAILED=0
verdict() {  # <name> <log> <want PASS|FAIL>
  local got=FAIL; grep -q "^PASS" "$2" && got=PASS
  local pw; pw=$(grep -h "^nor_flash" "$2" | sed 's/.*power off/power off/' | paste -sd ';' -)
  if [ "$got" = "$3" ]; then echo "  ok    $1: $got (wanted $3) [$pw]" | tee -a "$LOG"
  else echo "  WRONG $1: $got (wanted $3) [$pw]" | tee -a "$LOG"; FAILED=1; fi
}
echo "(g) retention across power-domain switching" | tee -a "$LOG"
G=("run_ap_tb.sh 1 3 15 pd" "run_ap_tb.sh 16 3 15 pd" "run_mic_tb.sh cim 15 1 appd")
for b in "${G[@]}"; do
  (cd "$W/n8" && bash sim/$b > "$W/n8/g_${b// /_}.log" 2>&1) &
  (cd "$W/n8vol" && bash sim/$b > "$W/n8vol/g_${b// /_}.log" 2>&1) &
  wait
  verdict "$b" "$W/n8/g_${b// /_}.log" PASS
  verdict "$b, NOR_VOLATILE (negative control)" "$W/n8vol/g_${b// /_}.log" FAIL
done
echo "(h) injected faults, microphone bench (cim 15 1 d4)" | tee -a "$LOG"
(cd "$W/n8" && bash sim/run_mic_tb.sh cim 15 1 d4 > "$W/n8/h_build.log" 2>&1)
verdict "no fault" "$W/n8/h_build.log" PASS
grep -h "^nor_flash" "$W/n8/h_build.log" | sed 's/^/        counters: /' | tee -a "$LOG"
BIN="$W/n8/sim/obj_mic_cim_d4/Vtb_cim_mic"
H=("flip_used_conv1:+NOR0_FI=2 +NOR0_FA=64 +NOR0_FS=0 +NOR0_FB=7 +NOR0_FV=100000000:FAIL"
   "flip_unused_tile12:+NOR0_FI=2 +NOR0_FA=96 +NOR0_FS=0 +NOR0_FB=7 +NOR0_FV=100000000:PASS"
   "flip_used_dwstore:+NOR1_FI=2 +NOR1_FA=0 +NOR1_FS=0 +NOR1_FB=7 +NOR1_FV=100000000:FAIL"
   "flip_once_used_conv1:+NOR0_FI=2 +NOR0_FA=64 +NOR0_FS=0 +NOR0_FB=7 +NOR0_FV=1:FAIL"
   "stuck0_used_conv1:+NOR_FAIL_OK +NOR0_FI=1 +NOR0_FA=64 +NOR0_FS=0 +NOR0_FB=7 +NOR0_FV=0:?"
   "stuck1_used_conv1:+NOR_FAIL_OK +NOR0_FI=1 +NOR0_FA=64 +NOR0_FS=0 +NOR0_FB=7 +NOR0_FV=1:?")
i=0
for h in "${H[@]}"; do
  IFS=: read -r name pa want <<< "$h"
  (cd "$W/n8" && "$BIN" $pa > "$W/n8/h_$name.log" 2>&1) &
  i=$((i + 1)); [ $((i % 2)) = 0 ] && wait
done; wait
for h in "${H[@]}"; do
  IFS=: read -r name pa want <<< "$h"
  if [ "$want" = "?" ]; then
    got=FAIL; grep -q "^PASS" "$W/n8/h_$name.log" && got=PASS
    echo "  info  $name: $got ($(grep -m1 -E '^RESULT|failed its verify' "$W/n8/h_$name.log" | cut -c1-120))" | tee -a "$LOG"
  else verdict "$name" "$W/n8/h_$name.log" "$want"; fi
done
s0=FAIL; grep -q "^PASS" "$W/n8/h_stuck0_used_conv1.log" && s0=PASS
s1=FAIL; grep -q "^PASS" "$W/n8/h_stuck1_used_conv1.log" && s1=PASS
if [ "$s0" != "$s1" ]; then echo "  ok    stuck cell: exactly one value (the one that differs from the programmed bit) fails" | tee -a "$LOG"
else echo "  WRONG stuck cell: stuck-at-0 $s0, stuck-at-1 $s1" | tee -a "$LOG"; FAILED=1; fi
[ "$FAILED" = 0 ] && echo "N8: PASS" | tee -a "$LOG" || { echo "N8: FAIL" | tee -a "$LOG"; exit 1; }

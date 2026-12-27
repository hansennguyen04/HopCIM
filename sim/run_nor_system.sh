#!/usr/bin/env bash
# Gate V9 (docs/nor/NOR2_GATES.md) on copies of this tree in $NOR_WORK (default ~/APlus_Project/nor_work), so that the
# branch's own logs and objects are not touched. Writes sim/logs/nor2_system.log. (Version 1's N8 script: commit 53cd055.)
#  (g) retention: the HopCIM-AP power-domain benches, with the flash arrays in the switched domains (PD_CIM, PD_DWU), must
#      pass with power events reaching both arrays; negative control: the same in a copy whose rtl/nor_flash.sv starts with
#      `define NOR_VOLATILE (cells scrambled at every power event) must FAIL.
#  (h) faults in the microphone bench (cim 15 1 d4, 101 decisions), ECC on: a flip on every read, a flip on one read, and a
#      stuck cell (both values) at a used conv1 bit (page {tile 8, group 0}, array 0, bit 7) must PASS with CE equal to the
#      reads the fault changed and UE = 0; two flipped bits in that page must be flagged (UE equal to the changed reads,
#      sticky flag); a flip in a programmed but unused tile (12) gives PASS with CE = UE = 0; one and two flipped bits in a
#      used depthwise-store word (word 0) give CE and UE. Control, a copy with `define NOR_ECC 0: the flip on every read and
#      the stuck cell that changes the bit FAIL, the single-read flip passes unnoticed (CE = UE = 0).
#  (i) counters (cim 15 1 d4, the original built from git archive 50aff35 and this branch, both with tb/nor_count.sv):
#      engine page reads = 32 x engine passes, and the passes and the store reads equal the original's.
# At most two benches run at a time.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
source "$HOME/APlus_Project/planenest/hw/xheep_env.sh" >/dev/null
PKG="$HOME/APlus_Project/planenest/hw/x-heep/hw/core-v-mini-mcu/include/xheep_obi_pkg.sv"
W="${NOR_WORK:-$HOME/APlus_Project/nor_work}"; LOG="$ROOT/sim/logs/nor2_system.log"
mk() { rm -rf "$W/$1"; mkdir -p "$W/$1"; (cd "$ROOT" && tar -c --exclude='./sim/obj_*' --exclude='./.git' --exclude='./sim/bin' --exclude='./sim/work_*' --exclude='./sim/*_all_vec' --exclude='./sim/*_mut' --exclude='./ShareToNYCU.pptx' . ) | tar -x -C "$W/$1"; }
mk v2sys && mk v2vol && mk v2ecc0
sed -i '1i `define NOR_VOLATILE   // V9 negative control only (this copy): the cells are scrambled at every power event' "$W/v2vol/rtl/nor_flash.sv"
sed -i '1i `define NOR_ECC 0      // V9 control only (this copy): no ECC' "$W/v2ecc0/rtl/nor_flash.sv"
echo "V9, $(date -u +%FT%TZ), branch $(git -C "$ROOT" rev-parse --short HEAD) + worktree" | tee "$LOG"
FAILED=0
pf() { grep -q "^PASS" "$1" && echo PASS || echo FAIL; }
fl() { grep -h "^nor_flash $2:" "$1" | grep -v ": fault mode" | sed -n "$3p"; }   # <log> <id> <line 1|2> of the final display (not the fault line)
num() { echo "$1" | grep -o "[0-9]* $2" | head -1 | cut -d' ' -f1; }     # <line> <word after the number>
ce_of() { num "$(fl "$1" "$2" 1)" corrected; }
ue_of() { num "$(fl "$1" "$2" 1)" uncorrectable; }
hits_of() { fl "$1" "$2" 2 | sed 's/.*changed by the fault //'; }
reads_of() { fl "$1" "$2" 2 | sed 's/.*fault page reads \([0-9]*\),.*/\1/'; }
ok() { echo "  ok    $1" | tee -a "$LOG"; }
bad() { echo "  WRONG $1" | tee -a "$LOG"; FAILED=1; }

echo "(g) retention across power-domain switching" | tee -a "$LOG"
G=("run_ap_tb.sh 1 3 15 pd" "run_ap_tb.sh 16 3 15 pd" "run_mic_tb.sh cim 15 1 appd")
for b in "${G[@]}"; do
  (cd "$W/v2sys" && bash sim/$b > "$W/v2sys/g_${b// /_}.log" 2>&1) &
  (cd "$W/v2vol" && bash sim/$b > "$W/v2vol/g_${b// /_}.log" 2>&1) &
  wait
  a="$W/v2sys/g_${b// /_}.log"; v="$W/v2vol/g_${b// /_}.log"
  pw="$(grep -h "^nor_flash [01]:.*power" "$a" | sed 's/.*power off/power off/' | paste -sd ';' -)"
  e0="CE $(ce_of "$a" 0)/$(ce_of "$a" 1), UE $(ue_of "$a" 0)/$(ue_of "$a" 1)"
  if [ "$(pf "$a")" = PASS ] && echo "$pw" | grep -qv "power off 0, on 0;power off 0, on 0"; then ok "$b: PASS, power events reached the flashes [$pw], engine/store $e0"
  else bad "$b: $(pf "$a") [$pw]"; fi
  if [ "$(pf "$v")" = FAIL ]; then ok "$b, NOR_VOLATILE (negative control): FAIL, as it must"; else bad "$b, NOR_VOLATILE: PASS (must fail)"; fi
done

echo "(h) injected faults, microphone bench (cim 15 1 d4)" | tee -a "$LOG"
for t in v2sys v2ecc0; do (cd "$W/$t" && bash sim/run_mic_tb.sh cim 15 1 d4 > "$W/$t/h_build.log" 2>&1) & done; wait
for t in v2sys v2ecc0; do
  l="$W/$t/h_build.log"
  if [ "$(pf "$l")" = PASS ] && [ "$(ce_of "$l" 0)" = 0 ] && [ "$(ue_of "$l" 0)" = 0 ]; then ok "$t, no fault: PASS, CE = UE = 0"; else bad "$t, no fault: $(pf "$l")"; fi
  grep -h "^nor_flash" "$l" | sed 's/^/        /' | tee -a "$LOG"
done
EV="+NOR0_FI=2 +NOR0_FA=64 +NOR0_FS=0 +NOR0_FB=7 +NOR0_FV=100000000"
H=("flip_every_conv1:0:$EV"
   "flip_once_conv1:0:+NOR0_FI=2 +NOR0_FA=64 +NOR0_FS=0 +NOR0_FB=7 +NOR0_FV=1"
   "stuck0_conv1:0:+NOR_FAIL_OK +NOR0_FI=1 +NOR0_FA=64 +NOR0_FS=0 +NOR0_FB=7 +NOR0_FV=0"
   "stuck1_conv1:0:+NOR_FAIL_OK +NOR0_FI=1 +NOR0_FA=64 +NOR0_FS=0 +NOR0_FB=7 +NOR0_FV=1"
   "double_conv1:0:$EV +NOR0_FB2=8"
   "flip_unused_tile12:0:+NOR0_FI=2 +NOR0_FA=96 +NOR0_FS=0 +NOR0_FB=7 +NOR0_FV=100000000"
   "single_dwstore:1:+NOR1_FI=2 +NOR1_FA=0 +NOR1_FS=0 +NOR1_FB=7 +NOR1_FV=100000000"
   "double_dwstore:1:+NOR1_FI=2 +NOR1_FA=0 +NOR1_FS=0 +NOR1_FB=7 +NOR1_FB2=8 +NOR1_FV=100000000")
run_set() {  # <copy> <names...>
  local t="$1"; shift; local i=0
  for h in "${H[@]}"; do
    IFS=: read -r name id pa <<< "$h"
    [[ " $* " == *" $name "* ]] || continue
    (cd "$W/$t" && "$W/$t/sim/obj_mic_cim_d4/Vtb_cim_mic" $pa > "$W/$t/h_$name.log" 2>&1) &
    i=$((i + 1)); [ $((i % 2)) = 0 ] && wait
  done; wait
}
run_set v2sys flip_every_conv1 flip_once_conv1 stuck0_conv1 stuck1_conv1 double_conv1 flip_unused_tile12 single_dwstore double_dwstore
run_set v2ecc0 flip_every_conv1 flip_once_conv1 stuck0_conv1 stuck1_conv1
desc() { echo "$(pf "$1"), CE $(ce_of "$1" "$2"), UE $(ue_of "$1" "$2"), fault page reads $(reads_of "$1" "$2"), changed by the fault $(hits_of "$1" "$2")"; }
single() {  # <name> <id>: PASS, CE = changed reads, UE = 0; <min changed reads>
  local l="$W/v2sys/h_$1.log" d; d="$(desc "$l" "$2")"
  if [ "$(pf "$l")" = PASS ] && [ "$(ce_of "$l" "$2")" = "$(hits_of "$l" "$2")" ] && [ "$(ue_of "$l" "$2")" = 0 ] && [ "$(hits_of "$l" "$2")" -ge "$3" ]; then ok "ECC on, $1: $d"
  else bad "ECC on, $1: $d"; fi
}
double() {  # <name> <id>: UE = changed reads > 0, sticky flag
  local l="$W/v2sys/h_$1.log" d; d="$(desc "$l" "$2")"
  if [ "$(ue_of "$l" "$2")" = "$(hits_of "$l" "$2")" ] && [ "$(hits_of "$l" "$2")" -gt 0 ] && fl "$l" "$2" 2 | grep -q "UE 1"; then ok "ECC on, $1: flagged; $d (bench verdict reported, not gated)"
  else bad "ECC on, $1: $d"; fi
}
single flip_every_conv1 0 2
single flip_once_conv1 0 1
[ "$(hits_of "$W/v2sys/h_flip_once_conv1.log" 0)" = 1 ] || bad "flip_once_conv1: more than one read changed"
single stuck0_conv1 0 0
single stuck1_conv1 0 0
s0=$(hits_of "$W/v2sys/h_stuck0_conv1.log" 0); s1=$(hits_of "$W/v2sys/h_stuck1_conv1.log" 0)
if { [ "$s0" = 0 ] && [ "$s1" -gt 0 ]; } || { [ "$s1" = 0 ] && [ "$s0" -gt 0 ]; }; then ok "stuck cell: exactly one value changes the stored bit (changed reads: stuck-at-0 $s0, stuck-at-1 $s1); both PASS, corrected"
else bad "stuck cell: changed reads stuck-at-0 $s0, stuck-at-1 $s1"; fi
for s in stuck0_conv1 stuck1_conv1; do echo "        $s: $(fl "$W/v2sys/h_$s.log" 0 1 | sed 's/.*program operations, //')" | tee -a "$LOG"; done
double double_conv1 0
l="$W/v2sys/h_flip_unused_tile12.log"
if [ "$(pf "$l")" = PASS ] && [ "$(ce_of "$l" 0)" = 0 ] && [ "$(ue_of "$l" 0)" = 0 ]; then ok "ECC on, flip_unused_tile12: $(desc "$l" 0)"; else bad "ECC on, flip_unused_tile12: $(desc "$l" 0)"; fi
single single_dwstore 1 1
double double_dwstore 1
echo "  control, ECC = 0:" | tee -a "$LOG"
cdesc() { echo "$(pf "$1"), CE $(ce_of "$1" "$2"), UE $(ue_of "$1" "$2"), changed reads $(hits_of "$1" "$2")"; }
l="$W/v2ecc0/h_flip_every_conv1.log"; [ "$(pf "$l")" = FAIL ] && ok "ECC 0, flip_every_conv1: $(cdesc "$l" 0) (the fault matters)" || bad "ECC 0, flip_every_conv1: $(cdesc "$l" 0)"
l="$W/v2ecc0/h_flip_once_conv1.log"
if [ "$(pf "$l")" = PASS ] && [ "$(ce_of "$l" 0)" = 0 ] && [ "$(ue_of "$l" 0)" = 0 ]; then ok "ECC 0, flip_once_conv1: $(cdesc "$l" 0) (unnoticed, as in version 1)"; else bad "ECC 0, flip_once_conv1: $(cdesc "$l" 0)"; fi
# the value that changes the stored bit, from the ECC-on runs (s0, s1): without ECC the controller writes the stuck value
# back into the page when it merges a word, so the stored bit then equals the stuck value and the changed reads are 0
if [ "$s0" -gt 0 ]; then chg=stuck0_conv1; same=stuck1_conv1; else chg=stuck1_conv1; same=stuck0_conv1; fi
if [ "$(pf "$W/v2ecc0/h_$chg.log")" = FAIL ] && [ "$(pf "$W/v2ecc0/h_$same.log")" = PASS ]; then ok "ECC 0, stuck cell: the value that changes the bit ($chg) FAILs, the other PASSes"
else bad "ECC 0, stuck cell: $chg $(pf "$W/v2ecc0/h_$chg.log"), $same $(pf "$W/v2ecc0/h_$same.log")"; fi

echo "(i) counters against the original (cim 15 1 d4)" | tee -a "$LOG"
BASE="$W/baseline_50aff35"
[ -f "$BASE/rtl/cim_engine.sv" ] || { mkdir -p "$BASE" && git -C "$ROOT" archive 50aff35 | tar -x -C "$BASE"; }
cnt_build() {  # <tree> <dir>
  local T="$1" d="$2" RTL=()
  for m in nor_flash cim_engine cim_fe mfcc_ded cim_log2fix16 cim_seq pdm_dec cim_audio cim_endpoint; do [ -f "$T/rtl/$m.sv" ] && RTL+=("$T/rtl/$m.sv"); done
  mkdir -p "$d"
  verilator --binary --timing -Wno-fatal -j 4 -O2 --top-module tb_cim_mic -GDED=0 -GCLKDIV=15 -GNET_K=1 -GS=1 -GB1=0 -GDWU=4 -GAP=0 -GAPC=0 \
    -Mdir "$d/obj" -MAKEFLAGS "OBJCACHE=" -I"$T/rtl" -I"$T/tb" "$PKG" "${RTL[@]}" "$T/tb/tb_cim_mic.sv" "$ROOT/tb/nor_count.sv" > "$d/build.log" 2>&1 \
    && (cd "$T" && "$d/obj/Vtb_cim_mic" > "$d/run.log" 2>&1)
}
cnt_build "$BASE" "$W/v2cnt_base" & cnt_build "$ROOT" "$W/v2cnt_nor" & wait
bp=$(grep -h "NOR_COUNT engine passes" "$W/v2cnt_base/run.log" | awk '{print $4}'); bs=$(grep -h "NOR_COUNT store reads" "$W/v2cnt_base/run.log" | awk '{print $4}')
np=$(grep -h "NOR_COUNT engine passes" "$W/v2cnt_nor/run.log" | awk '{print $4}'); ns=$(grep -h "NOR_COUNT store reads" "$W/v2cnt_nor/run.log" | awk '{print $4}')
er=$(num "$(fl "$W/v2cnt_nor/run.log" 0 1)" "page reads"); sr=$(num "$(fl "$W/v2cnt_nor/run.log" 1 1)" "page reads")
echo "  original: $(pf "$W/v2cnt_base/run.log"), $bp engine passes, $bs store reads; branch: $(pf "$W/v2cnt_nor/run.log"), $np engine passes, $ns store reads, flash counters: engine $er page reads, store $sr reads" | tee -a "$LOG"
if [ -n "$bp" ] && [ "$bp" = "$np" ] && [ "$er" = "$((32 * np))" ] && [ "$bs" = "$ns" ] && [ "$sr" = "$bs" ]; then ok "engine page reads = 32 x passes ($er = 32 x $np); passes and store reads equal the original's"
else bad "counters"; fi
[ "$FAILED" = 0 ] && echo "V9: PASS" | tee -a "$LOG" || { echo "V9: FAIL" | tee -a "$LOG"; exit 1; }

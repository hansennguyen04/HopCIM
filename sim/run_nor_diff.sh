#!/usr/bin/env bash
# Gate N3 (docs/nor/NOR_GATES.md), run for version 2 as gate V4 (docs/nor/NOR2_GATES.md: N3 exactly as written, no exception):
# differential test of the NOR-flash branch against the original HopCIM. (Version 1's log, sim/logs/nor_diff.log: commit 53cd055.)
# The baseline is `git archive 50aff35`, unpacked outside both worktrees ($NOR_WORK, default ~/APlus_Project/nor_work);
# neither worktree is written except this branch's sim/logs/nor2_diff.log. Both builds get the same trace binder
# (tb/nor_trace.sv: every engine pass with its 16 results, every depthwise-unit result, every run's class and logits,
# cycles from the first engine pass) and run the same bench with the same vectors; the traces must be identical.
#   sim/run_nor_diff.sh [bench ...]     benches: seq_d4 stream_d4 mic_d4 net2 (default: all four)
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
source "$HOME/APlus_Project/planenest/hw/xheep_env.sh" >/dev/null
PKG="$HOME/APlus_Project/planenest/hw/x-heep/hw/core-v-mini-mcu/include/xheep_obi_pkg.sv"
W="${NOR_WORK:-$HOME/APlus_Project/nor_work}"; BASE="$W/baseline_50aff35"
mkdir -p "$W"
if [ ! -f "$BASE/rtl/cim_engine.sv" ]; then
  mkdir -p "$BASE" && git -C "$ROOT" archive 50aff35 | tar -x -C "$BASE"
fi
LOG="$ROOT/sim/logs/nor2_diff.log"
BENCHES=("$@"); [ ${#BENCHES[@]} = 0 ] && BENCHES=(seq_d4 stream_d4 mic_d4 net2)
P4=(-GS=1 -GB1=0 -GDWU=4 -GAP=0 -GAPC=0)
build_run() {  # <tree root> <tag> <bench>
  local T="$1" tag="$2" b="$3" top tbf G=() RUN=() RTL=() d="$W/v2diff_$2_$3"
  for m in nor_flash cim_engine cim_fe mfcc_ded cim_log2fix16 cim_seq pdm_dec cim_audio cim_gseq cim_endpoint; do
    [ -f "$T/rtl/$m.sv" ] && RTL+=("$T/rtl/$m.sv")
  done
  case "$b" in
    seq_d4)    top=tb_cim_seq;    G=(-GDED=0 "${P4[@]}") ;;
    stream_d4) top=tb_cim_stream; G=(-GDED=0 "${P4[@]}") ;;
    mic_d4)    top=tb_cim_mic;    G=(-GDED=0 -GCLKDIV=15 -GNET_K=1 "${P4[@]}") ;;
    net2)      top=tb_cim_net2;   G=(-GDWU=0); RUN=(+NIMG=4 +IMG0=0) ;;
  esac
  mkdir -p "$d"
  verilator --binary --timing -Wno-fatal -j 4 -O2 --top-module $top "${G[@]}" -Mdir "$d/obj" -MAKEFLAGS "OBJCACHE=" \
    -I"$T/rtl" -I"$T/tb" "$PKG" "${RTL[@]}" "$T/tb/$top.sv" "$ROOT/tb/nor_trace.sv" > "$d/build.log" 2>&1 \
    || { echo "BUILD FAILED: $tag $b"; tail -20 "$d/build.log"; return 1; }
  (cd "$T" && "$d/obj/V$top" ${RUN[@]+"${RUN[@]}"} "+NOR_TRACE=$d/trace.txt" > "$d/run.log" 2>&1)
  grep -q "^PASS" "$d/run.log" || { echo "BENCH FAILED: $tag $b"; tail -5 "$d/run.log"; return 1; }
}
FAILED=0
{ echo "V4 (N3 as written) differential, $(date -u +%FT%TZ): baseline $BASE (git archive 50aff35) vs branch $(git -C "$ROOT" rev-parse --short HEAD)+worktree"; } | tee "$LOG"
for b in "${BENCHES[@]}"; do
  build_run "$BASE" base "$b" & build_run "$ROOT" nor "$b" & wait
  A="$W/v2diff_base_$b/trace.txt"; B="$W/v2diff_nor_$b/trace.txt"
  if [ ! -s "$A" ] || [ ! -s "$B" ]; then echo "$b: FAIL (no trace)" | tee -a "$LOG"; FAILED=1; continue; fi
  na=$(wc -l < "$A"); np=$(grep -c "^P" "$A"); nr=$(grep -c "^R" "$A"); nd=$(grep -c "^D" "$A"); nl=$(grep -c "^L" "$A")
  ra=$(grep -m1 "^RESULT" "$W/v2diff_base_$b/run.log"); rb=$(grep -m1 "^RESULT" "$W/v2diff_nor_$b/run.log")
  if cmp -s "$A" "$B"; then
    echo "$b: IDENTICAL, $na lines ($np passes, $nr results, $nd depthwise results, $nl runs); sha256 $(sha256sum < "$A" | cut -c1-16)" | tee -a "$LOG"
  else
    echo "$b: DIFFERENT ($na vs $(wc -l < "$B") lines); first difference:" | tee -a "$LOG"
    diff "$A" "$B" | head -6 | tee -a "$LOG"; FAILED=1
  fi
  echo "   baseline: $ra" | tee -a "$LOG"; echo "   branch:   $rb" | tee -a "$LOG"
done
[ "$FAILED" = 0 ] && echo "V4: PASS" | tee -a "$LOG" || { echo "V4: FAIL" | tee -a "$LOG"; exit 1; }

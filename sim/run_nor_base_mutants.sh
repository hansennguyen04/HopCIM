#!/usr/bin/env bash
# N5 baseline: the original's mutant scripts on the original at 50aff35 (git archive in ~/APlus_Project/nor_work/baseline_50aff35,
# outside both worktrees), so that each mutant's caught / not caught is compared at the same commit as the branch's
# (docs/nor/NOR_RESULTS.md, N5). The stored mutant logs of the original are from older commits.
# One script fix, made identically in both copies: run_net2_mutants.py's N7c anchor (the stride line changed in 50150a7, so the
# script stops before N7c on the original too).
# Needs the ignored vectors tb/{net4,net5,ad}_vec and sim/{net4,net5,ad}_all_vec in the copy (copied from the original worktree).
# As on the branch (sim/run_nor_networks.sh), the net4, net5 and ad mutant scripts need their bench built and run first; run_net4_tb.sh
# runs from a copy without its "rtl/ identical to 704882a" line (a git check, which fails on the original at 50aff35 too).
#   sim/run_nor_base_mutants.sh [net4 net5 ad net2 ap]     log: sim/logs/nor_base_mutants.log, outputs sim/logs/nor_base_<x>.out
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; B="$HOME/APlus_Project/nor_work/baseline_50aff35"
source "$HOME/APlus_Project/planenest/hw/xheep_env.sh" >/dev/null 2>&1
LOG="$ROOT/sim/logs/nor_base_mutants.log"; STEPS=("$@"); [ ${#STEPS[@]} -gt 0 ] || STEPS=(net4 net5 ad net2 ap)
echo "== $(date -u +%FT%TZ), baseline copy of 50aff35 in $B" >> "$LOG"
cd "$B"
for s in "${STEPS[@]}"; do
  t0=$SECONDS; rc=0
  case $s in
    net4) sed '/N5: rtl\/ identical to 704882a/d' sim/run_net4_tb.sh > sim/.nor_run_net4_tb.sh
          taskset -c 0-3 bash sim/.nor_run_net4_tb.sh all > "$ROOT/sim/logs/nor_base_${s}_tb.out" 2>&1 || rc=$? ;;
    net5) taskset -c 0-3 bash sim/run_net5_tb.sh all > "$ROOT/sim/logs/nor_base_${s}_tb.out" 2>&1 || rc=$? ;;
    ad)   taskset -c 0-3 bash sim/run_ad_tb.sh all > "$ROOT/sim/logs/nor_base_${s}_tb.out" 2>&1 || rc=$? ;;
  esac
  [ -e "$ROOT/sim/logs/nor_base_${s}_tb.out" ] && echo "$s bench: exit $rc, $(grep -cE 'PASS' "$ROOT/sim/logs/nor_base_${s}_tb.out") PASS lines" | tee -a "$LOG"
  taskset -c 0-3 python3 "sim/run_${s}_mutants.py" > "$ROOT/sim/logs/nor_base_$s.out" 2>&1 || rc=$?
  echo "$s: exit $rc ($((SECONDS - t0)) s)" | tee -a "$LOG"
  grep -E "PASS|FAIL|caught|CAUGHT|killed|survived" "$ROOT/sim/logs/nor_base_$s.out" | tail -14 | sed 's/^/    /' | tee -a "$LOG"
done

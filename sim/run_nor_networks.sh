#!/usr/bin/env bash
# The other networks' existing benches and mutant runs on the NOR-flash branch (docs/nor/NOR_RESULTS.md), one after another, on at
# most 4 cores (taskset: the machine resets under full parallel load). The scripts are the original's; their checks are unchanged.
# One deviation: run_net4_tb.sh refuses to run unless rtl/ equals 704882a (the fourth network's gate ran on unchanged RTL). On this
# branch rtl/ differs by design, so that line alone is dropped from a temporary copy (sim/.nor_run_net4_tb.sh), deleted afterwards.
# Needs the ignored vectors sim/{net4,net5,ad}_all_vec, tb/{net4,net5,ad}_vec (copied from the original).
#   sim/run_nor_networks.sh [step ...]    steps: net4 net5 ad net2 bt1 g5a net4mut net5mut admut net2mut apmut (default: all, in this order)
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
source "$HOME/APlus_Project/planenest/hw/xheep_env.sh" >/dev/null 2>&1   # verilator on PATH for the Python mutant scripts
LOG="$ROOT/sim/logs/nor2_networks.log"; PY="$HOME/venvs/kwsgate/bin/python"; TS=(taskset -c "${CORES:-0-3}")   # CORES: another core set
STEPS=("$@"); [ ${#STEPS[@]} -gt 0 ] || STEPS=(net4 net5 ad net2 bt1 g5a net4mut net5mut admut net2mut apmut)
run() {                                             # run <step> <command ...>: one summary line, the output in sim/logs/nor2_net_<step>.out (version 2; version 1: nor_*, commit 53cd055)
  local s="$1"; shift; local t0=$SECONDS rc=0
  "${TS[@]}" "$@" > "$ROOT/sim/logs/nor2_net_$s.out" 2>&1 || rc=$?
  echo "$s: exit $rc ($((SECONDS - t0)) s): $*" | tee -a "$LOG"
  grep -E "PASS|FAIL|caught|killed|survived|N[0-9] |G[0-9] |AD[0-9] " "$ROOT/sim/logs/nor2_net_$s.out" | tail -12 | sed 's/^/    /' | tee -a "$LOG"
}
echo "== $(date -u +%FT%TZ), branch $(git rev-parse --short HEAD) + worktree" >> "$LOG"
for s in "${STEPS[@]}"; do
  case $s in
    net4)    sed '/N5: rtl\/ identical to 704882a/d' sim/run_net4_tb.sh > sim/.nor_run_net4_tb.sh
             run net4 bash sim/.nor_run_net4_tb.sh all; rm -f sim/.nor_run_net4_tb.sh ;;
    net5)    run net5 bash sim/run_net5_tb.sh all ;;
    ad)      run ad bash sim/run_ad_tb.sh all ;;
    net2)    run net2 bash sim/run_net2_all.sh 10000 16 ;;   # 16 shards, as the original; on 4 cores
    bt1)     run bt1 bash sim/run_ad_bt1.sh ;;
    g5a)     run g5a bash sim/run_net5_g5a.sh ;;
    net4mut) run net4mut python3 sim/run_net4_mutants.py ;;
    net5mut) run net5mut python3 sim/run_net5_mutants.py ;;
    admut)   run admut python3 sim/run_ad_mutants.py ;;
    net2mut) run net2mut python3 sim/run_net2_mutants.py ;;
    apmut)   run apmut python3 sim/run_ap_mutants.py ;;
    *) echo "unknown step $s"; exit 2 ;;
  esac
done

#!/usr/bin/env bash
# Gate N9 (docs/nor/NOR_GATES.md): the original's SoC checks on the NOR-flash branch. The Verilator SoC models are built
# by xheep/build.sh in an X-HEEP tree made by xheep/setup.sh for this worktree ($XH, default ~/APlus_Project/nor_work/
# xheep_nor), into $NOR_WORK/soc; the firmware is unchanged. Each app's UART PASS line must equal the original's
# (sim/logs/soc_<app>_<variant>.uart.log in commit 50aff35). Writes sim/logs/nor2_soc.log (version 2, gate V10; version 1's
# nor_soc.log: commit 53cd055).
#   sim/run_nor_soc.sh <variant> <app> ...       variant: cim_s (xheep/build.sh sim-s) or cim (sim)
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
W="${NOR_WORK:-$HOME/APlus_Project/nor_work}"; export XH="${XH:-$W/xheep_nor}"
VAR="$1"; shift
mkdir -p "$ROOT/sim/bin"; cp "$W/soc/Vtestharness_$VAR" "$ROOT/sim/bin/Vtestharness_$VAR"
LOG="$ROOT/sim/logs/nor2_soc.log"; FAILED=0
for app in "$@"; do
  SIMVAR=$VAR bash "$ROOT/sim/run_soc.sh" "$app" > /dev/null 2>&1
  got=$(grep -m1 -- "-> PASS\|-> FAIL" "$ROOT/sim/logs/soc_${app}_$VAR.uart.log" 2>/dev/null)
  ref=""; for r in "soc_${app}_$VAR" "soc_${app}_cim" "soc_${app}"; do   # the original's log of this variant, else of R6b
    git -C "$ROOT" cat-file -e "50aff35:sim/logs/$r.uart.log" 2>/dev/null && { ref=$r; break; }; done
  want=$(git -C "$ROOT" show "50aff35:sim/logs/$ref.uart.log" 2>/dev/null | grep -m1 -- "-> PASS\|-> FAIL")
  cyc=$(grep -m1 "Simulation finished after" "$ROOT/sim/logs/soc_${app}_$VAR.run.log" | grep -o "[0-9]* clock" | cut -d' ' -f1)
  cyc0=$(git -C "$ROOT" show "50aff35:sim/logs/$ref.run.log" 2>/dev/null | grep -m1 "Simulation finished after" | grep -o "[0-9]* clock" | cut -d' ' -f1)
  if [ -n "$got" ] && [ "$got" = "$want" ] && [[ "$got" == *"-> PASS" ]]; then v=same; else v=DIFFERENT; FAILED=1; fi
  echo "$VAR $app: $v | branch: $got | original ($ref): $want | SoC cycles $cyc (original $cyc0)" | tee -a "$LOG"
done
[ "$FAILED" = 0 ]

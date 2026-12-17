#!/usr/bin/env bash
# BT2 and BT3 of docs/AD_BOARD_GATES.md: the board's program, the same machine code, on the Verilator model of X-HEEP with the endpoint.
#   run_ad_soc.sh [<program.elf>]      default: planenest/hw/hopcim_ad_nexys_15m36.elf
# Model: xheep/build.sh <tree of configs/kws_sim_640k.py> sim-ad-640, with OUT=sim/bin. The memory image is the program plus the weights at 0x40000
# and three configuration words (model/gen_ad_board.py sim). BT2: every value exact, one offset K for all run lengths. BT3: with one weight bit flipped
# after the load check, the program must report a failure.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; HW="$HOME/APlus_Project/planenest/hw"
ELF="$(readlink -f "${1:-$HW/hopcim_ad_nexys_15m36.elf}")"; BIN="$ROOT/sim/bin/Vtestharness_cim_ad"
source "$HW/xheep_env.sh" > /dev/null
for t in bt2 bt3; do
  W="$ROOT/sim/work_ad_$t"; LOG="$ROOT/sim/logs/ad_soc_$t"; mkdir -p "$W"; rm -f "$W/uart0.log"; F=(); [ $t = bt3 ] && F=(fault)
  python3 "$ROOT/model/gen_ad_board.py" sim "$ELF" "$W/main.hex" ${F[@]+"${F[@]}"} | sed "s#$ROOT/##"
  ( cd "$W" && { XHEEP_NO_TRACE=1 timeout 7200 "$BIN" +firmware=main.hex > run.log 2>&1 || true; }
    { echo "program $(sha256sum "$ELF" | cut -c1-16)"; tr -d '\000\r' < uart0.log; } > "$LOG.uart.log" ) &
done; wait
cat "$ROOT"/sim/logs/ad_soc_bt2.uart.log; echo "--- BT3: one weight bit flipped after the load check"; cat "$ROOT"/sim/logs/ad_soc_bt3.uart.log
ok=1
grep -q -- "-> PASS" "$ROOT/sim/logs/ad_soc_bt2.uart.log" && echo "BT2 outputs and one K: pass" || { ok=0; echo "BT2: FAIL"; }
grep -q -- "-> FAIL" "$ROOT/sim/logs/ad_soc_bt3.uart.log" && grep -q "128 tiles, 0 wrong column sums" "$ROOT/sim/logs/ad_soc_bt3.uart.log" && echo "BT3 the fault is reported: pass" || { ok=0; echo "BT3: FAIL"; }
[ $ok = 1 ]

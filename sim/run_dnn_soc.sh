#!/usr/bin/env bash
# N7 of docs/NET4_GATES.md, first part: the board's program, the same machine code, on the Verilator model of X-HEEP with the endpoint. It fixes K
# (go -> interrupt minus the flow's go -> done), which is written into docs/NET4_RESULTS.md and committed before the board is used.
#   run_dnn_soc.sh [<program.elf>]      default: planenest/hw/hopcim_dnn_nexys_15m36.elf
# Model: sim/bin/Vtestharness_cim_ad (the anomaly detection one, as in run_ad_soc.sh). The memory image is the program with net4_cfg.baud set
# (model/gen_net4_board.py sim). Pass: every value exact and one K for all 80 runs. Log: sim/logs/dnn_soc.uart.log (first line: the program's SHA-256).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; HW="$HOME/APlus_Project/planenest/hw"
ELF="$(readlink -f "${1:-$HW/hopcim_dnn_nexys_15m36.elf}")"; BIN="$ROOT/sim/bin/Vtestharness_cim_ad"
W="$ROOT/sim/work_dnn"; LOG="$ROOT/sim/logs/dnn_soc.uart.log"
source "$HW/xheep_env.sh" > /dev/null
mkdir -p "$W"; rm -f "$W/uart0.log"
python3 "$ROOT/model/gen_net4_board.py" sim "$ELF" "$W/main.hex" | sed "s#$ROOT/##"
( cd "$W" && { XHEEP_NO_TRACE=1 timeout 3600 "$BIN" +firmware=main.hex > run.log 2>&1 || true; } )
{ echo "program $(sha256sum "$ELF" | cut -c1-16)"; tr -d '\000\r' < "$W/uart0.log"; } > "$LOG"
cat "$LOG"
grep -q -- "-> PASS" "$LOG" && echo "N7, system simulation: every value exact, one K: pass" || { echo "N7, system simulation: FAIL"; exit 1; }

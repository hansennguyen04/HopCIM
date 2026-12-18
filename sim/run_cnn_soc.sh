#!/usr/bin/env bash
# G7 of docs/NET5_GATES.md, first part: the board's program, the same machine code, on the Verilator model of X-HEEP with the endpoint built with
# the general convolution mode. It fixes K (go -> interrupt minus the flow's go -> done), which is written into docs/NET5_RESULTS.md and committed
# before the board is used.
#   run_cnn_soc.sh [<program.elf>]      default: planenest/hw/hopcim_cnn_nexys_15m36.elf
# Model: sim/bin/Vtestharness_cim_gconv (xheep/build.sh <640 KiB tree> sim-gconv-640). The memory image is the program with net5_cfg.baud set
# (model/gen_net5_board.py sim). Pass: every check exact and one K for all 100 runs. Log: sim/logs/cnn_soc.uart.log (first line: the program's SHA-256).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; HW="$HOME/APlus_Project/planenest/hw"
ELF="$(readlink -f "${1:-$HW/hopcim_cnn_nexys_15m36.elf}")"; BIN="$ROOT/sim/bin/Vtestharness_cim_gconv"
W="$ROOT/sim/work_cnn"; LOG="$ROOT/sim/logs/cnn_soc.uart.log"
source "$HW/xheep_env.sh" > /dev/null
mkdir -p "$W"; rm -f "$W/uart0.log"
python3 "$ROOT/model/gen_net5_board.py" sim "$ELF" "$W/main.hex" | sed "s#$ROOT/##"
( cd "$W" && { XHEEP_NO_TRACE=1 timeout 7200 "$BIN" +firmware=main.hex > run.log 2>&1 || true; } )
{ echo "program $(sha256sum "$ELF" | cut -c1-16)"; tr -d '\000\r' < "$W/uart0.log"; } > "$LOG"
cat "$LOG"
grep -q -- "-> PASS" "$LOG" && echo "G7, system simulation: every check exact, one K: pass" || { echo "G7, system simulation: FAIL"; exit 1; }

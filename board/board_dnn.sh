#!/usr/bin/env bash
# Gate N7 of docs/NET4_GATES.md on the Nexys A7: the fourth network (ARM DNN-S) with the program the flow wrote, on the anomaly detection bitstream.
#   usage: board/board_dnn.sh            (linked as planenest/hw/board_dnn.sh)
# Before the board is used it checks: the bitstream is BT4's (SHA-256, gate N5); the system simulation's log (sim/logs/dnn_soc.uart.log) is from this
# program; and the K it fixed is in docs/NET4_RESULTS.md as committed. Then board_run.sh programs the FPGA, loads the program and waits for "done".
# Verdict: every result line equals the simulation's, so all 8,880 values are exact and all 80 runs = prediction + the same K.
# Requirements: board connected and powered, SW0 up (debug), SW2 down (JTAG boot), Vivado Hardware Manager closed. Logs: planenest/hw/*_board_<date>.*
set -uo pipefail
ROOT="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"; HW="$HOME/APlus_Project/planenest/hw"
BIT="$HW/bitstreams/xheep_nexys_bscan_cim128kad.bit"; ELF="$HW/hopcim_dnn_nexys_15m36.elf"; REF="$ROOT/sim/logs/dnn_soc.uart.log"
BIT_SHA=f73653da787d77cd6376dfdb22e3c27d1c79bc2bfb4f3d90f40663ef84a750c1; RES=docs/NET4_RESULTS.md; TMO="${TMO:-180}"

[ "$(sha256sum "$BIT" | cut -d' ' -f1)" = "$BIT_SHA" ] || { echo "the bitstream is not BT4's: $BIT"; exit 1; }
[ "$(sed -n 's/^program //p' "$REF")" = "$(sha256sum "$ELF" | cut -c1-16)" ] || { echo "the simulation log is from another program: run sim/run_dnn_soc.sh"; exit 1; }
KLINE="$(grep "cycles - prediction" "$REF")"
git -C "$ROOT" cat-file -e "HEAD:$RES" 2>/dev/null && git -C "$ROOT" diff --quiet HEAD -- "$RES" && git -C "$ROOT" show "HEAD:$RES" | grep -qF -- "$KLINE" \
    || { echo "K from the simulation is not in $RES as committed (gate N7: it is committed before the board is used)"; exit 1; }
echo "checked: bitstream BT4 (${BIT_SHA:0:16}), program $(sha256sum "$ELF" | cut -c1-16) = the simulation's, K committed in $RES"

before="$(ls "${ELF%.elf}"_board_*.uart.log 2>/dev/null)"
"$HW/board_run.sh" "$ELF" "$BIT" "$TMO" | sed -n '1,/^finished\|^timeout/p'           # its progress lines, not its copy of the UART log
L="$(ls -t "${ELF%.elf}"_board_*.uart.log 2>/dev/null | head -1)"
[ -n "$L" ] && ! grep -qxF "$L" <<< "$before" || { echo "no new UART log: the board run did not start"; exit 1; }
OUT="${L%.uart.log}"
tr -d '\000\r' < "$L" | sed '/^$/d' | tee "$OUT.txt"
grep -q "^done" "$OUT.txt" || { echo "NOT FINISHED (no result; may be repeated): see $OUT.*.log"; exit 1; }
# the reference without its first line, "program <sha>", which sim/run_dnn_soc.sh adds (the firmware prints its own "program: ..." line, which stays)
if diff <(sed '1{/^program [0-9a-f]\{16\}$/d}' "$REF" | sed '/^$/d') "$OUT.txt" > "$OUT.diff"; then
    echo "N7: PASS, every line equals the system simulation's ($(basename "$L"))"
else
    echo "N7: NOT equal to the system simulation ($(basename "$L")):"; cat "$OUT.diff"; exit 1
fi

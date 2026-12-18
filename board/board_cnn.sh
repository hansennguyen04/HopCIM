#!/usr/bin/env bash
# Gate G7 of docs/NET5_GATES.md on the Nexys A7, with the general convolution mode's bitstream (xheep/build.sh <tree> gconv-256):
#   cnn     the fifth network (ARM CNN-S) with the program the flow wrote: every result line must equal the system simulation's
#           (sim/logs/cnn_soc.uart.log), so every check is exact (c0, c1 by CRC-32 of the whole map; d2 to d4 every byte) and all 100 runs take
#           the prediction + the same K, which was committed in docs/NET5_RESULTS.md before the board is used
#   dnn     DNN-S's program (gate N7 of NET4_GATES.md): every result line equals its system simulation's (sim/logs/dnn_soc.uart.log)
#   ad kws resnet   board/board_ad.sh with this bitstream: anomaly detection in three parts (BT5, BT6), keyword spotting 67,856 and ResNet8
#           155,882 cycles go -> interrupt (BT7)
#   usage: board/board_cnn.sh [cnn|dnn|ad|kws|resnet ...]     default: all five, in this order   (linked as planenest/hw/board_cnn.sh)
# Before the board is used it checks: the bitstream's SHA-256 is the one in docs/NET5_RESULTS.md as committed; the CNN-S simulation log is from this
# program and its K line is in NET5_RESULTS.md as committed.
# Requirements: board connected and powered, SW0 up (debug), SW2 down (JTAG boot), Vivado Hardware Manager closed. Logs: planenest/hw/*_board_<date>.*
set -uo pipefail
ROOT="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"; HW="$HOME/APlus_Project/planenest/hw"
BIT="$HW/bitstreams/xheep_nexys_bscan_cim128kgconv.bit"; RES=docs/NET5_RESULTS.md; TMO="${TMO:-300}"
CNN="$HW/hopcim_cnn_nexys_15m36.elf"; DNN="$HW/hopcim_dnn_nexys_15m36.elf"

committed() { git -C "$ROOT" cat-file -e "HEAD:$RES" 2>/dev/null && git -C "$ROOT" diff --quiet HEAD -- "$RES" && git -C "$ROOT" show "HEAD:$RES" | grep -qF -- "$1"; }
BSHA="$(sha256sum "$BIT" | cut -d' ' -f1)"
committed "$BSHA" || { echo "the bitstream's SHA-256 ($BSHA) is not in $RES as committed"; exit 1; }

# a program that prints "done": board_run.sh, then every line against its system simulation's (the reference's first line "program <sha>" is the
# simulation script's own)
same_as_sim() {  # name, program, reference log, gate
    local ELF="$2" REF="$3" before L OUT
    [ "$(sed -n 's/^program //p' "$REF")" = "$(sha256sum "$ELF" | cut -c1-16)" ] || { echo "$1: the simulation log is from another program ($REF)"; return 1; }
    before="$(ls "${ELF%.elf}"_board_*.uart.log 2>/dev/null)"
    "$HW/board_run.sh" "$ELF" "$BIT" "$TMO" | sed -n '1,/^finished\|^timeout/p'
    L="$(ls -t "${ELF%.elf}"_board_*.uart.log 2>/dev/null | head -1)"
    [ -n "$L" ] && ! grep -qxF "$L" <<< "$before" || { echo "$1: no new UART log, the board run did not start"; return 1; }
    OUT="${L%.uart.log}"
    tr -d '\000\r' < "$L" | sed '/^$/d' | tee "$OUT.txt"
    grep -q "^done" "$OUT.txt" || { echo "$1: NOT FINISHED (no result; may be repeated): see $OUT.*.log"; return 1; }
    if diff <(sed '1{/^program [0-9a-f]\{16\}$/d}' "$REF" | sed '/^$/d') "$OUT.txt" > "$OUT.diff"; then
        echo "$4: PASS, every line equals the system simulation's ($(basename "$L"))"
    else
        echo "$4: NOT equal to the system simulation ($(basename "$L")):"; cat "$OUT.diff"; return 1
    fi
}

rc=0; others=()
for w in ${@:-cnn dnn ad kws resnet}; do
    case "$w" in
        cnn) KLINE="$(grep "cycles - prediction" "$ROOT/sim/logs/cnn_soc.uart.log")"
             committed "$KLINE" || { echo "K from the simulation is not in $RES as committed (G7: it is committed before the board is used)"; exit 1; }
             echo "checked: bitstream ${BSHA:0:16} and K committed in $RES"
             echo "== ARM CNN-S"; same_as_sim "CNN-S" "$CNN" "$ROOT/sim/logs/cnn_soc.uart.log" "G7 CNN-S" || rc=1 ;;
        dnn) echo; echo "== ARM DNN-S"; same_as_sim "DNN-S" "$DNN" "$ROOT/sim/logs/dnn_soc.uart.log" "G7 DNN-S (N7's check)" || rc=1 ;;
        ad|kws|resnet) others+=("$w") ;;
        *) echo "unknown: $w"; exit 1 ;;
    esac
done
if [ ${#others[@]} -gt 0 ]; then echo; BIT="$BIT" "$ROOT/board/board_ad.sh" "${others[@]}" || rc=1; fi
echo; [ $rc = 0 ] && echo "G7: every part asked for passed" || echo "G7: a part failed or did not finish (see above)"
exit $rc

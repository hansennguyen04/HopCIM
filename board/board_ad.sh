#!/usr/bin/env bash
# Gates BT5 to BT7 of docs/AD_BOARD_GATES.md on the Nexys A7: the anomaly detection network in three parts, then (same bitstream) keyword spotting
# and ResNet8 with their existing programs.
#   usage: board/board_ad.sh [ad|kws|resnet ...]        default: all three
# ad: programs the FPGA, loads the program with GDB and, each time it stops at ad_chunk_wait, writes the next 16-KiB chunk of weights (sim/ad_board,
#     model/gen_ad_board.py) into its buffer. Verdict: every result line must equal the system simulation's (sim/logs/ad_soc_bt2.uart.log), written before
#     the board run; that fixes the offset K.
# kws, resnet: board_run.sh with the same bitstream.
# Requirements: board connected and powered, SW0 up (debug), SW2 down (JTAG boot), Vivado Hardware Manager closed. Logs: planenest/hw/*_board_<date>.*.log
set -uo pipefail
ROOT="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"; HW="$HOME/APlus_Project/planenest/hw"; XH="$HW/x-heep"
BIT="${BIT:-$HW/bitstreams/xheep_nexys_bscan_cim128kad.bit}"; ELF="${ELF:-$HW/hopcim_ad_nexys_15m36.elf}"; REF="$ROOT/sim/logs/ad_soc_bt2.uart.log"
KWS="$HW/hopcim_seq_dwu_nexys.elf"; RES="$HW/hopcim_resnet_nexys_15m36.elf"
UART="${UART:-/dev/ttyUSB1}"; TMO="${TMO:-240}"; PORT="${GDB_PORT:-3333}"
OCD=""; GDB=""; CAT=""
trap 'kill $GDB $OCD $CAT 2>/dev/null; echo; echo "interrupted"; exit 130' INT TERM
source "$HW/xheep_env.sh" > /dev/null

run_ad() {
    local OUT="${ELF%.elf}_board_$(date +%Y%m%d_%H%M%S)" t
    [ "$(sed -n 's/^program //p' "$REF")" = "$(sha256sum "$ELF" | cut -c1-16)" ] || { echo "the simulation log is from another program: $REF"; return 1; }
    [ "$(ls "$ROOT"/sim/ad_board/w??.bin 2>/dev/null | wc -l)" = 17 ] || { echo "weights missing: run model/gen_ad_board.py"; return 1; }
    lsusb | grep -q "0403:6010" || { echo "Nexys A7 (FTDI 0403:6010) not found on USB"; return 1; }
    [ -e "$UART" ] || { echo "$UART missing (try UART=/dev/ttyUSB0)"; return 1; }
    echo "[1/4] programming $(basename "$BIT")"
    ( cd "$XH" && timeout 120 openocd -c "gdb_port disabled" -c "telnet_port disabled" -c "tcl_port disabled" \
        -f tb/nexys-a7-program-fpga.cfg -c "pld load 0 $BIT" -c shutdown ) > "$OUT.program.log" 2>&1 \
      || { echo "programming failed, see $OUT.program.log"; grep -q LIBUSB_ERROR_BUSY "$OUT.program.log" && echo "the cable is in use: close the Vivado Hardware Manager or an earlier run"; return 1; }
    sleep 1
    echo "[2/4] UART capture -> $OUT.uart.log"
    stty -F "$UART" 9600 raw -echo -ixon -ixoff cs8 -cstopb -parenb
    cat "$UART" > "$OUT.uart.log" & CAT=$!
    echo "[3/4] OpenOCD"
    ( cd "$XH" && exec openocd -c "gdb_port $PORT" -f tb/core-v-mini-mcu-nexys-bscan.cfg ) > "$OUT.openocd.log" 2>&1 & OCD=$!
    sleep 4
    echo "[4/4] GDB: program, then 17 chunks of weights (timeout ${TMO} s)"
    {   echo "set remotetimeout 2000"; echo "target remote localhost:$PORT"; echo "load"; echo "break ad_chunk_wait"; echo "continue"
        for k in $(seq 0 16); do
            echo "print ad_chunk == $k"
            printf 'restore %s/sim/ad_board/w%02d.bin binary &ad_buf\n' "$ROOT" "$k"
            [ "$k" = 16 ] && echo "delete"
            echo "continue"
        done; } > "$OUT.gdb"
    riscv64-unknown-elf-gdb -batch -x "$OUT.gdb" "$ELF" < /dev/null > "$OUT.gdb.log" 2>&1 & GDB=$!
    for ((t = 0; t < TMO; t++)); do
        grep -q "^done" "$OUT.uart.log" 2>/dev/null && break
        if [ "$t" -gt 5 ] && ! kill -0 $GDB 2>/dev/null; then sleep 5; break; fi        # GDB stopped early: an error, unless the program has just finished
        sleep 1
    done
    sleep 1; kill $GDB $OCD $CAT 2>/dev/null; wait $GDB $OCD $CAT 2>/dev/null; OCD=""; GDB=""; CAT=""
    tr -d '\000\r' < "$OUT.uart.log" | sed '/^$/d' | tee "$OUT.txt"
    if ! grep -q "^done" "$OUT.txt"; then
        echo "NOT FINISHED (no result, may be repeated): see $OUT.gdb.log"; tail -3 "$OUT.gdb.log"
        grep -q "dtmcontrol is 0" "$XH/openocd_fpga.log" 2>/dev/null && echo "the debugger cannot reach the CPU: push switch SW0 up and run again"
        return 1
    fi
    if diff <(grep -v "^program\|^$\|^HopCIM ad: 20" "$REF") <(grep -v "^HopCIM ad: 20" "$OUT.txt") > "$OUT.diff"; then echo "BT5 and BT6: PASS, every line equals the simulation's"
    else echo "BT5/BT6: NOT equal to the simulation:"; cat "$OUT.diff"; return 1; fi
}

run_other() {  # name, program, seconds (these programs do not print "done", so board_run.sh waits that long), pattern, lines that must match
    echo; echo "== $1"
    "$HW/board_run.sh" "$2" "$BIT" "$3" | tail -32 | cut -c1-150
    local L; L="$(ls -t "${2%.elf}"_board_*.uart.log | head -1)"
    if [ "$(tr -d '\000\r' < "$L" | grep -cE "$4")" -ge "$5" ]; then echo "BT7 $1: PASS ($L)"; else echo "BT7 $1: NOT as expected ($L)"; return 1; fi
}

rc=0
for w in ${@:-ad kws resnet}; do
    case "$w" in
        ad) echo "== anomaly detection in three parts"; run_ad || rc=1 ;;
        kws) run_other "keyword spotting" "$KWS" 60 "go -> interrupt\): 67856\.\.67856 cycles|seq: 60 runs bit-exact -> PASS" 2 || rc=1 ;;
        resnet) run_other "ResNet8" "$RES" 45 "go -> interrupt\): 155882\.\.155882 cycles|resnet: 20 images bit-exact -> PASS" 2 || rc=1 ;;
        *) echo "unknown: $w"; exit 1 ;;
    esac
done
exit $rc

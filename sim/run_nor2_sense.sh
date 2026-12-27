#!/usr/bin/env bash
# Timing sensitivity of version 2 (docs/nor/NOR2_GATES.md §3: reported, not gated). For each case a copy of the branch (rtl, tb,
# model, sim scripts) in $NOR_WORK/v2sense_<case>, with defines put before the RTL (the engine's and the sequencer's
# parameter defaults read them; nothing else differs):
#   L1_4M    4.096 MHz, read 200 ns  -> L = 1, P = 9    the branch's defaults (a copy without defines)
#   L2_4M    4.096 MHz, read 300 ns  -> L = 2           `define NOR_READ_NS 300
#   L2_5M    5.12 MHz,  read 300 ns  -> L = 2, P = 11   NOR_CLK_PS 195313, NOR_READ_NS 300; the store at L = 1 (NOR_DWS_READ_NS 195)
#   L4_15M   15.36 MHz, read 200 ns  -> L = 4, P = 31   NOR_CLK_PS 65104, NOR_READ_NS 200; the store at L = 1 (NOR_DWS_READ_NS 65)
#   P20_4M   4.096 MHz, write 20 us  -> L = 1, P = 82   `define NOR_PROG_NS 20000
# Each runs run_seq_tb.sh cim d4 (20 clips: logits and class, cycles per inference, the flashes' program operations and busy
# cycles) and HOPMON=1 run_mic_tb.sh cim <div> 1 d4 at the case's clock (divider 4, 5 or 15: 81,920, 102,400 or 307,200
# cycles per 20-ms hop): every decision against the golden model, overruns, the worst hop. Writes sim/logs/nor2_sense.log.
#   sim/run_nor2_sense.sh [case ...]   (default: all five, one after another)
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; LOG="$ROOT/sim/logs/nor2_sense.log"; W="${NOR_WORK:-$HOME/APlus_Project/nor_work}"
CASES=("$@"); [ ${#CASES[@]} -gt 0 ] || CASES=(L1_4M L2_4M L2_5M L4_15M P20_4M)
echo "== $(date -u +%FT%TZ), branch $(git -C "$ROOT" rev-parse --short HEAD) + worktree" >> "$LOG"
for c in "${CASES[@]}"; do
  case $c in
    L1_4M)  D=();                                                              DIV=4 ;;
    L2_4M)  D=("NOR_READ_NS 300");                                             DIV=4 ;;
    L2_5M)  D=("NOR_CLK_PS 195313" "NOR_READ_NS 300" "NOR_DWS_READ_NS 195");   DIV=5 ;;
    L4_15M) D=("NOR_CLK_PS 65104" "NOR_READ_NS 200" "NOR_DWS_READ_NS 65");     DIV=15 ;;
    P20_4M) D=("NOR_PROG_NS 20000");                                           DIV=4 ;;
    *) echo "unknown case $c"; exit 2 ;;
  esac
  T="$W/v2sense_$c"; rm -rf "$T"; mkdir -p "$T/sim/logs"        # a copy, so the branch's logs and objects are not touched
  cp -a "$ROOT/rtl" "$ROOT/tb" "$ROOT/model" "$T/"; cp -a "$ROOT"/sim/*.sh "$ROOT"/sim/*.py "$T/sim/"
  for d in ${D[@]+"${D[@]}"}; do sed -i "1i \`define $d" "$T/rtl/nor_flash.sv"; done
  s=$(bash "$T/sim/run_seq_tb.sh" cim d4 2>&1)
  sl=$(echo "$s" | grep -E "^RESULT|^PASS|^FAIL" | tr '\n' ' ')
  fl=$(echo "$s" | grep -E "^nor_flash" | sed -E 's/; power off.*//; s/, [0-9]+ verify reads, [0-9]+ erases//; s/flags verify ([0-9]), CE ([0-9]), UE ([0-9]); ECC ([0-9]); /verify error \1, ECC \4, /; s/; fault page reads.*//' | tr '\n' ' ')
  HOPMON=1 bash "$T/sim/run_mic_tb.sh" cim "$DIV" 1 d4 > /dev/null 2>&1
  ml="$T/sim/logs/mic_tb_cim$([ "$DIV" != 15 ] && echo "_div$DIV")_d4_hm.log"
  m="$(grep -E '^decisions:|^RESULT|^PASS|^FAIL|HOPMON' "$ml" | tr '\n' ' '); $(grep -c 'overrun' "$ml") overrun lines"
  echo "$c | defines: ${D[*]:-none} | seq d4: $sl| $fl| mic divider $DIV d4: $m" | tee -a "$LOG"
done

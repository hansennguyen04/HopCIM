#!/usr/bin/env bash
# Timing sensitivity (docs/nor/NOR_GATES.md §5, reported, not gated): the flash's sense time SENSE_CYC = C cycles per tile.
# For each C, a copy of the branch (rtl, tb, model, sim scripts) in ~/APlus_Project/nor_work/sense_C<C>, with `define NOR_SENSE_CYC C
# put before the RTL (the engine's parameter default reads it; nothing else differs), runs:
#   run_seq_tb.sh cim d4                 the 20 clips: every logit and class, and the cycles of one inference
#   HOPMON=1 run_mic_tb.sh cim 4 1 d4    live audio at 4.096 MHz (81,920 cycles per 20-ms hop): every decision, no overrun, worst hop
#   HOPMON=1 run_mic_tb.sh cim 5 1 d4    the same at 5.12 MHz (102,400 cycles per hop), the next clock of the PDM divider
# C = 1 is the branch itself (the default). Writes sim/logs/nor_sense.log.   sim/run_nor_sense.sh [C ...]   (default 1 2 3 7)
# DIV5_ONLY=1 runs only the 5.12-MHz bench, in copies made by an earlier run.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; LOG="$ROOT/sim/logs/nor_sense.log"; W="$HOME/APlus_Project/nor_work"
CS=("$@"); [ ${#CS[@]} -gt 0 ] || CS=(1 2 3 7)
echo "== $(date -u +%FT%TZ), branch $(git -C "$ROOT" rev-parse --short HEAD) + worktree" >> "$LOG"
for C in "${CS[@]}"; do
  if [ "$C" = 1 ]; then T="$ROOT"
  elif [ "${DIV5_ONLY:-0}" = 1 ]; then T="$W/sense_C$C"
  else
    T="$W/sense_C$C"; rm -rf "$W/sense_C$C"; mkdir -p "$T/sim/logs"
    cp -a "$ROOT/rtl" "$ROOT/tb" "$ROOT/model" "$T/"; cp -a "$ROOT"/sim/*.sh "$ROOT"/sim/*.py "$T/sim/"
    sed -i "1i \`define NOR_SENSE_CYC $C" "$T/rtl/nor_flash.sv"
  fi
  mic() {   # <divider>: the bench's summary lines and the number of overruns
    HOPMON=1 bash "$T/sim/run_mic_tb.sh" cim "$1" 1 d4 > /dev/null 2>&1
    local l="$T/sim/logs/mic_tb_cim_div$1_d4_hm.log"
    echo "$(grep -E '^decisions:|^RESULT|^PASS|^FAIL|HOPMON' "$l" | tr '\n' ' '); $(grep -c 'overrun' "$l") overruns"
  }
  if [ "${DIV5_ONLY:-0}" != 1 ]; then
    s=$(bash "$T/sim/run_seq_tb.sh" cim d4 2>&1 | grep -E "^RESULT|^PASS|^FAIL|full inference" | tr '\n' ' ')
    echo "C = $C | seq d4: $s | mic 4.096 MHz d4: $(mic 4)" | tee -a "$LOG"
  fi
  echo "C = $C | mic 5.12 MHz d4: $(mic 5)" | tee -a "$LOG"
done

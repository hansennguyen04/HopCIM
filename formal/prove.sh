#!/usr/bin/env bash
# The gates of docs/FORMAL_PLAN.md on the unmodified RTL:  formal/prove.sh <out dir> <worlds dir of the sweep> <dir with the sweep's broken variants>
# Needs the OSS CAD Suite (OSS_CAD=<its folder>; used: 2026-12-18) and Verilator. About 15 minutes, at most 4 processes.
set -uo pipefail
R="$(cd "$(dirname "$0")/.." && pwd)"; mkdir -p "$1"; OUT="$(realpath "$1")"; W="$(realpath "$2")"; V="$(realpath "$3")"; F="$R/formal"; G="$R/rtl/cim_gseq.sv"
export OSS_CAD="${OSS_CAD:-$HOME/tools/oss-cad-suite-20261218/oss-cad-suite}"; SMT="$OSS_CAD/bin/yosys-smtbmc --noprogress"
date; (cd "$R"; sha256sum -c formal/PLAN.sha256 2>/dev/null; sha256sum rtl/cim_gseq.sv rtl/nor_flash.sv rtl/cim_engine.sv formal/*.sv formal/*.sh formal/induct.py); "$OSS_CAD/bin/yosys" -V
for TW in 9 7; do                                     # 512 tiles as in the sweep, 128 as on the board
  export TW; "$F/flow.sh" "$OUT/tw$TW" "$G" "-D INV" | grep -E "assert|assume"; cd "$OUT/tw$TW"
  echo "== F1, $((1 << TW)) tiles, bitwuzla: the first cycles, then the induction step"
  $SMT -s bitwuzla -t 2 model.smt2 | grep Status; $SMT -s bitwuzla -i -t 1 model.smt2 | grep -E "Temporal|failed|Status"
  echo "== F2, $((1 << TW)) tiles, z3, every assertion on its own"; python3 "$F/induct.py" model.smt2 z3 4 900
done; export TW=9
echo "== F3: the contract machine alone, on the sweep's programs (and F5: is every record legal?)"; "$F/check_contract.sh" "$OUT/f3" "$W"
echo "== F4: a counterexample for each broken variant"
cex() { "$F/flow.sh" "$OUT/f4_$1" "$V/$1/cim_gseq.sv" "$2" > /dev/null && cd "$OUT/f4_$1" && $SMT -s yices -t 60 --dump-vcd cex.vcd model.smt2 > bmc.log; echo "($1) $(grep 'Assert failed' "$OUT/f4_$1/bmc.log" | sed 's/.*gseq_formal: //' | sort | tr '\n' ' ')in cycle $(grep Checking "$OUT/f4_$1/bmc.log" | tail -1 | sed 's/.*step \([0-9]*\).*/\1/'); $(grep -o 'Status.*' "$OUT/f4_$1/bmc.log")"; }
for v in a b c d g; do cex $v ""; done; cex e "-D SMALL"
echo "== F5: a run of two layers that ends"; "$F/flow.sh" "$OUT/f5" "$G" "-D SMALL -D COVER" > /dev/null; cd "$OUT/f5"; $SMT -s bitwuzla -c -t 80:90 model.smt2 | grep -E "Reached|Status"
date

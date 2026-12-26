#!/usr/bin/env bash
# The gates of docs/FORMAL_COUNT_PLAN.md:  formal/prove_count.sh <out dir> [only these gates, e.g. "C1 C4"]
# Needs the OSS CAD Suite (OSS_CAD=<its folder>; used: 2026-12-18), Verilator and the Python of the models. At most 4 processes.
set -uo pipefail
R="$(cd "$(dirname "$0")/.." && pwd)"; mkdir -p "$1"; OUT="$(realpath "$1")"; GATES="${2:-C1 C2 C3 C4 C5 C6}"; F="$R/formal"; PY="${PY:-$HOME/venvs/kwsgate/bin/python}"
export OSS_CAD="${OSS_CAD:-$HOME/tools/oss-cad-suite-20261218/oss-cad-suite}"; SMT="$OSS_CAD/bin/yosys-smtbmc --noprogress"
has() { [[ " $GATES " == *" $1 "* ]]; }
model() {  # <out dir> <count_top | count_rtl> <defines> [contract]
  local con="${4:-$F/contract.sv}" src g="" def="$3"; mkdir -p "$1"
  src="$con $F/count.sv $F/count_top.sv"
  [ "$2" = count_rtl ] && { src="$R/rtl/cim_gseq.sv $R/rtl/nor_flash.sv $R/rtl/cim_engine.sv $con $F/gseq_formal.sv $F/count.sv $F/count_top.sv"; def="$def -D RTL"; g="-G TW=$TW"; }
  (cd "$1" && "$OSS_CAD/bin/yosys" -Q -m slang -l yosys.log -p "read_slang --allow-use-before-declare -D NOR_FORMAL $def --top $2 $g $src; hierarchy -top $2
    flatten; proc; setundef -undriven -anyseq; opt_clean; async2sync; chformal -lower; opt -full; opt_clean -purge; memory_nordff; dffunmap; opt_clean; stat; setundef -undriven -anyseq; check -assert; write_smt2 -wires model.smt2" > /dev/null) || { grep -A12 -i error "$1/yosys.log"; return 1; }
}
induct() { python3 -I "$F/induct_core.py" prove "$1/model.smt2" "$2" "$F/count_lists.json" "$3" "${PROCS:-4}" 900; }   # PROCS: solver processes at a time
date; (cd "$R"; sha256sum -c formal/COUNT_PLAN.sha256 2>/dev/null; sha256sum rtl/cim_gseq.sv rtl/nor_flash.sv rtl/cim_engine.sv formal/contract.sv formal/gseq_formal.sv formal/count*.sv formal/tb_formula.sv formal/count_formula.py formal/induct_core.py formal/count_lists.json formal/prove_count.sh); "$OSS_CAD/bin/yosys" -V
if has C1 || has C2; then model "$OUT/c1" count_top "-D INV" || exit 1; grep -E "assert|assume" "$OUT/c1/yosys.log" | tail -2; fi
has C1 && { echo "== C1: the theorem on the contract machine, bitwuzla"; induct "$OUT/c1" count_top bitwuzla; }
has C2 && { echo "== C2: the same, yices"; induct "$OUT/c1" count_top yices; }
if has C3; then for TW in 7 9; do
  echo "== C3: the same beside cim_gseq.sv and cim_engine.sv (with nor_flash.sv), $((1 << TW)) tiles, bitwuzla"; model "$OUT/c3_$TW" count_rtl "-D INV" || exit 1; grep -E "assert|assume" "$OUT/c3_$TW/yosys.log" | tail -2; induct "$OUT/c3_$TW" count_rtl bitwuzla
done; fi
if has C4; then
  echo "== C4: the compiler's number is the formula, every legal record"; mkdir -p "$OUT/c4"
  "$PY" "$F/count_formula.py" programs; "$PY" "$F/count_formula.py" records "$OUT/c4/records.txt"
  (source "$HOME/APlus_Project/planenest/hw/xheep_env.sh" > /dev/null 2>&1; verilator --binary --timing -Wno-fatal -O3 --top-module tb_formula -Mdir "$OUT/c4/obj" -MAKEFLAGS "OBJCACHE=" "$F/contract.sv" "$F/count.sv" "$F/tb_formula.sv" > "$OUT/c4/build.log" 2>&1)
  "$OUT/c4/obj/Vtb_formula" +F="$OUT/c4/records.txt" | grep records
fi
if has C5; then
  echo "== C5: a counterexample for each change"; mkdir -p "$OUT/c5"
  sed 's/ENGINE = 9/ENGINE = 10/' "$F/contract.sv" > "$OUT/c5/engine10.sv"; sed 's/NEXT = 37/NEXT = 38/' "$F/contract.sv" > "$OUT/c5/next38.sv"; sed 's/BUSY_LOW = 32/BUSY_LOW = 33/' "$F/contract.sv" > "$OUT/c5/low33.sv"
  cex() { model "$OUT/c5/$1" count_top "$2" "${3:-}" && (cd "$OUT/c5/$1" && $SMT -s bitwuzla -t "${4:-70}" --dump-vcd cex.vcd model.smt2 > bmc.log; echo "$1: $(grep 'Assert failed' bmc.log | sed 's/.*count_top: //' | sort | tr '\n' ' ')in cycle $(grep Checking bmc.log | tail -1 | sed 's/.*step \([0-9]*\).*/\1/'); $(grep -o 'Status.*' bmc.log)"); }
  echo "   the induction script must fail on a wrong formula too (36 for 37):"; model "$OUT/c5/induct" count_top "-D INV -D BAD_36" && python3 -I "$F/induct_core.py" prove "$OUT/c5/induct/model.smt2" count_top "$F/count_lists.json" bitwuzla "${PROCS:-4}" 60 | sed -n '2p;$p'
  cex plus36 "-D BAD_36"; cex max8 "-D BAD_8"; cex last_w "-D BAD_LAST"; cex engine10 "" "$OUT/c5/engine10.sv"; cex next38 "" "$OUT/c5/next38.sv" 100; cex low33 "" "$OUT/c5/low33.sv"
fi
if has C6; then
  echo "== C6: a finished run of two records, the first paced by the engine, the second by the fetch"; model "$OUT/c6" count_top "-D COVER" || exit 1
  (cd "$OUT/c6" && $SMT -s bitwuzla -c -t 90:135 model.smt2 | grep -E "Reached|Status")
fi
date

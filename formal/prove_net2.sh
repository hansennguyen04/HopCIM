#!/usr/bin/env bash
# The gates of docs/FORMAL_NET2_PLAN.md:  formal/prove_net2.sh <out dir> [only these gates, e.g. "R1 R4"]
# R1 and R2 are one proof: the two theorems and all helper statements are one set of assertions. Needs the OSS CAD Suite (OSS_CAD=<its folder>; used: 2026-12-18), Verilator and
# the Python of the models. At most 4 processes.
set -uo pipefail
R="$(cd "$(dirname "$0")/.." && pwd)"; mkdir -p "$1"; OUT="$(realpath "$1")"; GATES="${2:-R1 R2 R3 R4 R5 R6 R7}"; F="$R/formal"; PY="${PY:-$HOME/venvs/kwsgate/bin/python}"
export OSS_CAD="${OSS_CAD:-$HOME/tools/oss-cad-suite-20261218/oss-cad-suite}"; SMT="$OSS_CAD/bin/yosys-smtbmc --noprogress"
has() { [[ " $GATES " == *" $1 "* ]]; }
model() {  # <out dir> <top> <defines> <yosys -G option> <sources...>
  local d="$1" top="$2" def="$3" g="$4"; shift 4; mkdir -p "$d"
  (cd "$d" && "$OSS_CAD/bin/yosys" -Q -m slang -l yosys.log -p "read_slang --allow-use-before-declare -D NOR_FORMAL $def --top $top $g $*; hierarchy -top $top
    flatten; proc; setundef -undriven -anyseq; opt_clean; async2sync; chformal -lower; opt -full; opt_clean -purge; memory_nordff; dffunmap; opt_clean; stat; setundef -undriven -anyseq; check -assert; write_smt2 -wires model.smt2" > /dev/null) || { grep -A12 -i error "$d/yosys.log"; return 1; }
  grep -E "assert|assume" "$d/yosys.log" | tail -2
}
rtl() { model "$OUT/rtl_$1" count_rtl_all "-D RTL -D INV" "-G TW=$1" "$R/rtl/cim_gseq.sv" "$R/rtl/nor_flash.sv" "$R/rtl/cim_engine.sv" "$F/contract_all.sv" "$F/gseq_formal_all.sv" "$F/count_all.sv" "$F/count_top_all.sv"; }
alone() { model "$OUT/$1" "$2" "-D CONTRACT_ONLY $3" "" "$F/contract.sv" "$F/contract_all.sv" "$F/count_all.sv" "$F/count_top_all.sv"; }
induct() { python3 -I "$F/net2_induct.py" "$OUT/$1/model.smt2" "$2" "$3" "${PROCS:-4}" "${LIMIT:-1800}"; }   # PROCS: solver processes at a time; LIMIT: seconds for one statement
date; (cd "$R"; sha256sum -c formal/NET2_PLAN.sha256 2>/dev/null; sha256sum rtl/cim_gseq.sv rtl/nor_flash.sv rtl/cim_engine.sv model/hopcim_flow.py formal/contract.sv formal/*_all.sv formal/net2_* formal/induct_core.py formal/prove_net2.sh); "$OSS_CAD/bin/yosys" -V
if has R1 || has R2; then for TW in 7 9; do
  echo "== R1 and R2: both theorems beside cim_gseq.sv and cim_engine.sv (with nor_flash.sv), every mode, $((1 << TW)) tiles, bitwuzla"; rtl $TW || exit 1; induct rtl_$TW count_rtl_all bitwuzla
done; fi
has R3 && { echo "== R3: the same, 128 tiles, other solvers: ${SECOND:-yices,z3}"; rtl 7 || exit 1; induct rtl_7 count_rtl_all "${SECOND:-yices,z3}"; }
if has R4; then
  echo "== R4: the new contract machine beside the frozen one, dense and general programs"; alone same same_contract "" || exit 1; induct same same_contract bitwuzla; induct same same_contract z3
fi
if has R5; then
  echo "== R5: the compiler's numbers"; mkdir -p "$OUT/r5"; "$PY" "$F/net2_formula.py" "$OUT/r5/new.txt" 2> /dev/null; "$PY" "$F/count_formula.py" records "$OUT/r5/old.txt"
  (source "$HOME/APlus_Project/planenest/hw/xheep_env.sh" > /dev/null 2>&1; verilator --binary --timing -Wno-fatal -O3 --top-module tb_formula_all -Mdir "$OUT/r5/obj" -MAKEFLAGS "OBJCACHE=" "$F/contract_all.sv" "$F/count_all.sv" "$F/tb_formula_all.sv" > "$OUT/r5/build.log" 2>&1)
  for f in new old; do echo -n "   $f shapes: "; "$OUT/r5/obj/Vtb_formula_all" +F="$OUT/r5/$f.txt" | grep records; done
  echo -n "   "; "$OUT/r5/obj/Vtb_formula_all" +COUNT | grep accepts
fi
if has R6 || has R7; then echo "== R6, and R7 on ResNet8's real program: RTL simulation in the harness of the proof"; python3 "$F/net2_changes.py" "$OUT/r6"; fi
if has R7; then
  echo "== R7: a finished run, first a convolution of ResNet8's mode, then a dense layer, found by the prover"; alone r7 count_top_all "-D COVER" || exit 1
  (cd "$OUT/r7" && $SMT -s bitwuzla -c -t "${COVER_T:-215:230}" --dump-vcd run.vcd model.smt2 | grep -E "Reached|Status")
fi
date

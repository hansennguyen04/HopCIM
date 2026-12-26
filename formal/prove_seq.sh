#!/usr/bin/env bash
# The gates of docs/FORMAL_SEQ_PLAN.md:  formal/prove_seq.sh <out dir> [only these gates, e.g. "Q1 Q4"]
# Q1 and Q2 are one proof: the two theorems and all helper statements are one set of assertions, formal/seq_check.sv and formal/seq_formal.sv. Theorem 3 is another: formal/seq_pair.sv.
# Needs the OSS CAD Suite (OSS_CAD=<its folder>; used: 2026-12-18), Verilator and the Python of the models. At most 4 processes.
set -uo pipefail
R="$(cd "$(dirname "$0")/.." && pwd)"; mkdir -p "$1"; OUT="$(realpath "$1")"; GATES="${2:-Q1 Q2 Q3 Q4 Q5 Q6 Q7}"; F="$R/formal"; PY="${PY:-$HOME/venvs/kwsgate/bin/python}"
export OSS_CAD="${OSS_CAD:-$HOME/tools/oss-cad-suite-20261218/oss-cad-suite}"; source "$F/seq_model.sh"
has() { [[ " $GATES " == *" $1 "* ]]; }
induct() { python3 -I "$F/seq_induct.py" "$OUT/$1/model.smt2" "$2" "$3" "${PROCS:-4}" "${LIMIT:-1800}" || FAILED=1; }
verilate() { (source "$HOME/APlus_Project/planenest/hw/xheep_env.sh" > /dev/null 2>&1; verilator --binary --timing --assert -DSIM -Wno-fatal -j 4 -MAKEFLAGS "OBJCACHE=" -I"$R/rtl" "${@:2}" > "$1.log" 2>&1) || { grep %Error "$1.log" | head; FAILED=1; }; }
export LC_ALL=C; FAILED=0; date; (cd "$R"; sha256sum -c formal/SEQ_PLAN.sha256; sha256sum rtl/cim_seq.sv rtl/cim_log2fix16.sv rtl/nor_flash.sv rtl/cim_engine.sv model/dwu_prediction.json formal/contract_seq.sv formal/seq_*.sv formal/tb_seq_*.sv formal/seq_*.py formal/induct_core.py formal/seq_model.sh formal/prove_seq.sh); "$OSS_CAD/bin/yosys" -V
if has Q1 || has Q2; then for TW in 7 9; do
  echo "== Q1 and Q2: both theorems beside cim_seq.sv and cim_engine.sv (with nor_flash.sv), $((1 << TW)) tiles, bitwuzla"; TW=$TW model "$OUT/one_$TW" seq_formal "-D INV" || exit 1; induct one_$TW seq_formal bitwuzla
done; fi
if has Q3; then echo "== Q3: the same, 128 tiles, yices and z3"; TW=7 model "$OUT/one_7" seq_formal "-D INV" || exit 1; for s in yices z3; do induct one_7 seq_formal $s; done; fi
if has Q4; then
  for TW in 7 9; do echo "== Q4: Theorem 3, two copies, $((1 << TW)) tiles, bitwuzla"; TW=$TW model "$OUT/two_$TW" seq_pair "-D INV" || exit 1; induct two_$TW seq_pair bitwuzla; done
  echo "   and yices and z3, 128 tiles"; for s in yices z3; do induct two_7 seq_pair $s; done
fi
if has Q4 || has Q5; then
  echo "== Q4 and Q5: the formulas against one simulated run for each of the 84 settings, and against the frozen prediction"
  verilate "$OUT/counts" -O3 -DINV --top-module tb_seq_all -Mdir "$OUT/counts" "$R"/rtl/cim_{log2fix16,seq,engine}.sv "$F/contract_seq.sv" "$F/seq_check.sv" "$F/seq_formal.sv" "$F/tb_seq_all.sv"
  "$OUT/counts/Vtb_seq_all" +COUNTS > "$OUT/counts.txt"; "$PY" "$F/seq_formula.py" "$OUT/counts.txt" || FAILED=1
fi
if has Q6; then
  echo "== Q6: the nine changes, and two extra ones"; python3 "$F/seq_changes.py" "$OUT/q6" || FAILED=1
  echo "   change 9 against Theorem 3, run by run from the reset, no helper statements:"; SEQ="$OUT/q6/change9/cim_seq.sv" model "$OUT/pair9" seq_pair "" || exit 1
  (cd "$OUT/pair9" && "$OSS_CAD/bin/yosys-smtbmc" --noprogress -s bitwuzla -t 62 model.smt2 | grep -E "Assert failed|Status") | tee "$OUT/pair9.log"; grep -q "Assert failed in seq_pair: e_" "$OUT/pair9.log" || FAILED=1
fi
if has Q7; then
  echo "== Q7: the two existing benches with the checker bound to the sequencer"; PKG="$HOME/APlus_Project/planenest/hw/x-heep/hw/core-v-mini-mcu/include/xheep_obi_pkg.sv"
  for b in seq stream; do
    verilate "$OUT/q7_$b" -O2 --top-module tb_cim_$b -GDED=0 -GS=1 -GB1=0 -GDWU=4 -GAP=0 -GAPC=0 -Mdir "$OUT/q7_$b" -I"$R/tb" "$PKG" "$R"/rtl/{cim_engine,cim_fe,mfcc_ded,cim_log2fix16,cim_seq,pdm_dec,cim_audio,cim_endpoint}.sv \
      "$F/contract_seq.sv" "$F/seq_check.sv" "$R/tb/tb_cim_$b.sv" "$F/seq_bind.sv"
    (cd "$R" && "$OUT/q7_$b/Vtb_cim_$b") > "$OUT/q7_$b.txt" 2>&1; grep -E "clips|hops 1|decisions|RESULT|CHECKER|Assertion|^PASS" "$OUT/q7_$b.txt"
    grep -q "^PASS" "$OUT/q7_$b.txt" && grep -q "CHECKER: .*no alarm" "$OUT/q7_$b.txt" || FAILED=1
    diff <(grep -vE "^- |CHECKER" "$OUT/q7_$b.txt") <(grep -vE "^- |^\[" "$R/sim/logs/${b}_tb_cim_d4.log") > "$OUT/q7_$b.diff" && echo "   every line of the bench is the same as in sim/logs/${b}_tb_cim_d4.log, without the checker" || { echo "   differs from sim/logs/${b}_tb_cim_d4.log"; head -5 "$OUT/q7_$b.diff"; }
  done
fi
date; [ $FAILED = 0 ] && echo "ALL PASS: $GATES" || { echo "FAIL"; exit 1; }

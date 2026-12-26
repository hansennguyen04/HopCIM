# Copyright 2026 HopCIM contributors. Licensed under the Apache License, Version 2.0.
# Sourced by formal/prove_seq.sh and formal/seq_changes.py:  model <out dir> <top> <defines>   builds the solver model of the sequencer beside the engine (SEQ: another cim_seq.sv; TW=9: 512 tiles)
OSS_CAD="${OSS_CAD:-$HOME/tools/oss-cad-suite-20261218/oss-cad-suite}"; SEQ_R="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
model() {
  local d="$1" top="$2" def="$3" r="$SEQ_R" f="$SEQ_R/formal" more=""; [ "$top" = seq_pair ] && more="$f/seq_pair.sv"; mkdir -p "$d"
  (cd "$d" && "$OSS_CAD/bin/yosys" -Q -m slang -l yosys.log -p "read_slang --allow-use-before-declare -D NOR_FORMAL $def --top $top -G TW=${TW:-7} -I $r/rtl $r/rtl/cim_log2fix16.sv ${SEQ:-$r/rtl/cim_seq.sv} $r/rtl/nor_flash.sv $r/rtl/cim_engine.sv $f/contract_seq.sv $f/seq_check.sv $f/seq_formal.sv $more
    hierarchy -top $top; flatten; proc; setundef -undriven -anyseq; opt_clean; async2sync; chformal -lower; opt -full; opt_clean -purge; memory_nordff; dffunmap; opt_clean; stat; setundef -undriven -anyseq; check -assert; write_smt2 -wires model.smt2" > /dev/null) || { grep -A12 -i error "$d/yosys.log"; return 1; }
  grep -E "assert|assume" "$d/yosys.log" | tail -1
}

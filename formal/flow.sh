#!/usr/bin/env bash
# Builds the SMT model of formal/gseq_formal.sv:  formal/flow.sh <out dir> [sequencer file] [yosys defines, default "-D INV"]
set -euo pipefail
R="$(cd "$(dirname "$0")/.." && pwd)"; OUT="$(realpath -m "$1")"; DUT="$(realpath "${2:-$R/rtl/cim_gseq.sv}")"; DEF="${3--D INV}"
export PATH="${OSS_CAD:-$HOME/tools/oss-cad-suite-20261218/oss-cad-suite}/bin:$PATH"; mkdir -p "$OUT"; cd "$OUT"
yosys -Q -m slang -l yosys.log -p "read_slang --allow-use-before-declare -D NOR_FORMAL $DEF --top gseq_formal -G TW=${TW:-9} $DUT $R/rtl/nor_flash.sv $R/rtl/cim_engine.sv $R/formal/contract.sv $R/formal/gseq_formal.sv; hierarchy -top gseq_formal
  flatten; proc; setundef -undriven -anyseq; opt_clean; async2sync; chformal -lower; opt -full; opt_clean -purge; memory_nordff; dffunmap; opt_clean; stat; setundef -undriven -anyseq; check -assert; write_rtlil model.il; write_smt2 -wires model.smt2; write_btor model.btor" > /dev/null || { grep -B3 -A12 -i error yosys.log; exit 1; }
grep -E "cells|assert|assume|memory bits|dff" yosys.log | tail -8

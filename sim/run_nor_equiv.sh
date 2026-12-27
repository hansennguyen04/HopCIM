#!/usr/bin/env bash
# The flash model before and after the block-RAM fix (docs/nor/NOR_RESULTS.md, N10) is the same circuit: yosys equivalence
# of rtl/nor_flash.sv at commit 8bb7991 (every simulation result before the fix was run with it; the later edits touch only
# simulation-only code) against the working copy, synthesis view (no fault or power models), small instance. Writes
# sim/logs/nor_equiv.log.   OSS_CAD=<folder of the OSS CAD Suite>
set -uo pipefail
R="$(cd "$(dirname "$0")/.." && pwd)"; O="${OSS_CAD:-$HOME/tools/oss-cad-suite-20261218/oss-cad-suite}"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
git -C "$R" show 8bb7991:rtl/nor_flash.sv | sed 's/^module nor_flash /module gold /' > "$T/gold.sv"
sed 's/^module nor_flash /module gate /' "$R/rtl/nor_flash.sv" > "$T/gate.sv"
P="-G NSUB=2 -G W=4 -G DEPTH=8 -G SECTOR=4 -G PROG_CYC=3 -G MAX_PULSES=2 -G ERASE_CYC=3"
{ echo "nor_flash.sv at 8bb7991 (gold) against the working copy (gate), $(date -u +%FT%TZ)"
  sha256sum "$T/gold.sv" "$T/gate.sv" | sed "s#$T/##"
  (cd "$T" && "$O/bin/yosys" -Q -m slang -p "read_slang -D NOR_FORMAL --top gold $P gold.sv; rename -top gold; design -stash gold;
    read_slang -D NOR_FORMAL --top gate $P gate.sv; rename -top gate; design -stash gate;
    design -copy-from gold -as gold gold; design -copy-from gate -as gate gate; proc; opt_clean; memory_map; opt_clean; async2sync;
    equiv_make gold gate eq; hierarchy -top eq; equiv_simple -seq 3; equiv_induct -seq 3; equiv_status -assert" 2>&1) \
    | grep -E "unproven|Proved|are proven|ERROR"
  echo "exit ${PIPESTATUS[0]}"
} | tee "$R/sim/logs/nor_equiv.log"
grep -q "exit 0" "$R/sim/logs/nor_equiv.log" && grep -q " 0 are unproven" "$R/sim/logs/nor_equiv.log"

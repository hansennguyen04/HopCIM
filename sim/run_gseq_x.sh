#!/usr/bin/env bash
# Builds tb/indep/tb_gseq_x.sv around a sequencer gseq_x and runs it on test worlds (docs/SEQ_SPEC.md, SWEEP_GATES.md, INDEP_GATES.md).
#   run_gseq_x.sh <out dir> <world dir>...        DUT="<files>" another sequencer (default: HopCIM's own, through tb/indep/gseq_x_ref.sv)
#   TB=<file> another bench (NOR-flash branch: tb/nor_gseq_x.sv, whose weight loading waits for the flash)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; OUT="$(realpath -m "$1")"; shift
source "$HOME/APlus_Project/planenest/hw/xheep_env.sh" >/dev/null
read -r -a DUT <<< "${DUT:-$ROOT/rtl/cim_gseq.sv $ROOT/tb/indep/gseq_x_ref.sv}"
mkdir -p "$OUT"
verilator --binary --timing -Wno-fatal -j 4 -O3 --top-module tb_gseq_x -Mdir "$OUT/obj" -MAKEFLAGS "OBJCACHE=" "$ROOT/rtl/nor_flash.sv" "$ROOT/rtl/cim_engine.sv" "${DUT[@]}" \
  "${TB:-$ROOT/tb/indep/tb_gseq_x.sv}" > "$OUT/build.log" 2>&1 || { tail -30 "$OUT/build.log"; exit 1; }
for w in "$@"; do n="$(basename "$w")"; echo "$n: $("$OUT/obj/Vtb_gseq_x" +W="$w" +CYC="$OUT/$n.cyc" | grep -v '^- ' | tee "$OUT/$n.log" | tail -2 | tr '\n' ' ')"; done

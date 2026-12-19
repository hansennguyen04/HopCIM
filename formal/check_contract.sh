#!/usr/bin/env bash
# F3 and the first half of F5 (docs/FORMAL_PLAN.md): formal/check_contract.sh <out dir> <worlds dir of the sweep>
set -euo pipefail
R="$(cd "$(dirname "$0")/.." && pwd)"; OUT="$(realpath -m "$1")"; W="$(realpath "$2")"; mkdir -p "$OUT"
source "$HOME/APlus_Project/planenest/hw/xheep_env.sh" >/dev/null
verilator --binary --timing -Wno-fatal -O3 --top-module tb_contract -Mdir "$OUT/obj" -MAKEFLAGS "OBJCACHE=" "$R/formal/contract.sv" "$R/formal/tb_contract.sv" > "$OUT/build.log" 2>&1
for w in "$W"/*_1; do n="$(basename "$w")"; echo "$n: $("$OUT/obj/Vtb_contract" +W="$w" +CYC="$OUT/$n.cyc" | grep runs)"; done
~/venvs/kwsgate/bin/python "$R/model/gseq_sweep.py" check "$OUT"

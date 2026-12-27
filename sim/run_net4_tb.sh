#!/usr/bin/env bash
# Fourth network (ARM DNN-S) in RTL simulation on the generic dense bench (docs/NET4_GATES.md). Vectors: ~/venvs/kwsgate/bin/python model/gen_net4_vectors.py
#   run_net4_tb.sh        N5, N1, then N2 and N4: every layer of 20 inputs, cycles per layer
#   run_net4_tb.sh all    N3 too: all 4,890 real and 2,000 stress inputs, checked by sim/net4_check.py against the frozen SHA-256 values
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
source "$HOME/APlus_Project/planenest/hw/xheep_env.sh" >/dev/null
PKG="$HOME/APlus_Project/planenest/hw/x-heep/hw/core-v-mini-mcu/include/xheep_obi_pkg.sv"
RTLD="$ROOT/rtl"; OBJ="${OBJ:-$ROOT/sim/obj_net4}"; LOG="${LOG:-$ROOT/sim/logs/net4_tb.log}"; ALL="$ROOT/sim/net4_all_vec"
RTL=(); for m in nor_flash cim_engine cim_fe mfcc_ded cim_log2fix16 cim_seq pdm_dec cim_audio cim_gseq cim_endpoint; do RTL+=("$RTLD/$m.sv"); done
cd "$ROOT"
{ git diff --quiet 704882a -- rtl/ && [ -z "$(git status --porcelain rtl/)" ] && echo "N5: rtl/ identical to 704882a"; } || { echo "N5 FAIL: rtl/ changed"; exit 1; }
~/venvs/kwsgate/bin/python -c "
import json, sys; sys.path.insert(0, 'model'); import gen_net4_vectors as g
g.check_program('tb/net4_vec', json.load(open('model/net4_prediction.json'))); print('N1: the program is the flow\'s (SHA-256 as frozen)')"
verilator --lint-only -Wall -I"$RTLD" -GTILES=128 -GSEQ_S=1 -GSEQ_DWU=4 -GSEQ_NET2=1 -GSEQ_DENSE=1 "$PKG" "${RTL[@]}" --top-module cim_endpoint > "$OBJ.lint.log" 2>&1 || { cat "$OBJ.lint.log"; exit 1; }
verilator --binary --timing -Wno-fatal -j 8 -O2 --top-module tb_cim_dense -Mdir "$OBJ" -MAKEFLAGS "OBJCACHE=" -I"$RTLD" "$PKG" "${RTL[@]}" "$ROOT/tb/tb_cim_dense.sv" > "$OBJ.build.log" 2>&1 \
  || { tail -30 "$OBJ.build.log"; exit 1; }
"$OBJ/Vtb_cim_dense" | tee "$LOG"; grep -q "^PASS" "$LOG"
[ "${1:-}" = all ] || exit 0
for d in "$ALL"/*/; do ( "$OBJ/Vtb_cim_dense" +VDIR="${d%/}" +NWIN="$(cat "$d/n")" > "$d/run.log" 2>&1 ) & done; wait
grep -h "^N3" "$ALL"/*/run.log | sed 's/^N3 [0-9]* inputs/N3 shard/' | sort | uniq -c | tee -a "$LOG"
grep -q FAIL "$ALL"/*/run.log && { echo "N3 FAIL: a shard failed" | tee -a "$LOG"; exit 1; }
python3 "$ROOT/sim/net4_check.py" "$ALL" | tee -a "$LOG"; grep -q "^N3 PASS" "$LOG"

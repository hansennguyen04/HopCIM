#!/usr/bin/env bash
# Fifth network (ARM CNN-S) in RTL simulation on the generic bench built with GCONV (docs/NET5_GATES.md). Vectors: ~/venvs/kwsgate/bin/python model/gen_net5_vectors.py
#   run_net5_tb.sh        lint (GCONV 0 and 1), G1, then G2 and G4: every layer of 20 inputs, cycles per layer
#   run_net5_tb.sh all    G3 too: all 4,890 real and 2,000 stress inputs, checked by sim/net5_check.py against the frozen SHA-256 values
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
source "$HOME/APlus_Project/planenest/hw/xheep_env.sh" >/dev/null
PKG="$HOME/APlus_Project/planenest/hw/x-heep/hw/core-v-mini-mcu/include/xheep_obi_pkg.sv"
RTLD="${RTLD:-$ROOT/rtl}"; OBJ="${OBJ:-$ROOT/sim/obj_net5}"; LOG="${LOG:-$ROOT/sim/logs/net5_tb.log}"; ALL="$ROOT/sim/net5_all_vec"
RTL=(); for m in nor_flash cim_engine cim_fe mfcc_ded cim_log2fix16 cim_seq pdm_dec cim_audio cim_gseq cim_endpoint; do RTL+=("$RTLD/$m.sv"); done
cd "$ROOT"
~/venvs/kwsgate/bin/python -c "
import json, sys; sys.path.insert(0, 'model'); import gen_net5_vectors as g
g.check_program('tb/net5_vec', json.load(open('model/net5_prediction.json'))); print('G1: the program is the flow\'s (SHA-256 as frozen)')" 2>/dev/null
for G in 0 1; do
  verilator --lint-only -Wall -I"$RTLD" -GTILES=128 -GSEQ_S=1 -GSEQ_DWU=4 -GSEQ_NET2=1 -GSEQ_DENSE=1 -GSEQ_GCONV=$G "$PKG" "${RTL[@]}" --top-module cim_endpoint \
    > "$OBJ.lint$G.log" 2>&1 || { cat "$OBJ.lint$G.log"; exit 1; }
done
echo "lint -Wall: clean with SEQ_GCONV 0 and 1"
verilator --binary --timing -Wno-fatal -j 8 -O2 --top-module tb_cim_dense -GGCONV=1 -Mdir "$OBJ" -MAKEFLAGS "OBJCACHE=" -I"$RTLD" "$PKG" "${RTL[@]}" "$ROOT/tb/tb_cim_dense.sv" \
  > "$OBJ.build.log" 2>&1 || { tail -30 "$OBJ.build.log"; exit 1; }
"$OBJ/Vtb_cim_dense" +PDIR=tb/net5_vec | tee "$LOG"; grep -q "^PASS" "$LOG"
[ "${1:-}" = all ] || exit 0
for d in "$ALL"/*/; do ( "$OBJ/Vtb_cim_dense" +PDIR=tb/net5_vec +VDIR="${d%/}" +NWIN="$(cat "$d/n")" > "$d/run.log" 2>&1 ) & done; wait
grep -h "^N3" "$ALL"/*/run.log | sed 's/^N3 [0-9]* inputs/G3 shard/' | sort | uniq -c | tee -a "$LOG"
grep -q FAIL "$ALL"/*/run.log && { echo "G3 FAIL: a shard failed" | tee -a "$LOG"; exit 1; }
python3 "$ROOT/sim/net5_check.py" "$ALL" | tee -a "$LOG"; grep -q "^G3 PASS" "$LOG"

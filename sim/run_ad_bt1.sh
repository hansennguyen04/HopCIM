#!/usr/bin/env bash
# BT1 of docs/AD_BOARD_GATES.md: the endpoint as the board will have it (128 tiles, S, depthwise unit, second network, SEQ_DENSE = 1) still runs
# the other two networks: ResNet8 exact on 20 images in 155,814 cycles, the keyword network exact on 20 clips in 67,789.
# The 20-image vectors are generated in the build directory, so tb/net2_vec (4 images) is not touched.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
source "$HOME/APlus_Project/planenest/hw/xheep_env.sh" >/dev/null
PKG="$HOME/APlus_Project/planenest/hw/x-heep/hw/core-v-mini-mcu/include/xheep_obi_pkg.sv"
OBJ="$ROOT/sim/obj_bt1"; RUN="$OBJ/run"; LOG="$ROOT/sim/logs/ad_bt1.log"; PY="${PY:-$HOME/venvs/planenest/bin/python}"
mkdir -p "$RUN/tb/net2_vec"; for d in "$ROOT"/tb/*_vec; do [ "$(basename "$d")" = net2_vec ] || ln -sfn "$d" "$RUN/tb/$(basename "$d")"; done
( cd "$ROOT/model" && "$PY" gen_net2_vectors.py 20 0 "$RUN/tb/net2_vec" )
RTL=(); for m in nor_flash cim_engine cim_fe mfcc_ded cim_log2fix16 cim_seq pdm_dec cim_audio cim_gseq cim_endpoint; do RTL+=("$ROOT/rtl/$m.sv"); done
verilator --lint-only -Wall -I"$ROOT/rtl" -GSEQ_S=1 -GSEQ_DWU=4 -GSEQ_NET2=1 -GSEQ_DENSE=1 "$PKG" "${RTL[@]}" --top-module cim_endpoint
for t in net2 seq; do
  S=(); [ $t = seq ] && S=(-GS=1)
  verilator --binary --timing -Wno-fatal -j 8 -O2 --top-module tb_cim_$t "${S[@]}" -GDWU=4 -GDENSE=1 -Mdir "$OBJ/$t" -MAKEFLAGS "OBJCACHE=" -I"$ROOT/rtl" -I"$ROOT/tb" \
    "$PKG" "${RTL[@]}" "$ROOT/tb/tb_cim_$t.sv" > "$OBJ/build_$t.log" 2>&1 || { tail -30 "$OBJ/build_$t.log"; exit 1; }
done
cd "$RUN"
{ sha256sum "${RTL[@]}" | sed "s#$ROOT/##"; "$OBJ/net2/Vtb_cim_net2" +NIMG=20 +IMG0=0; "$OBJ/seq/Vtb_cim_seq"; } > "$LOG" 2>&1 || true
[ "$(grep -c '^PASS' "$LOG")" = 2 ] && ! grep -q "^FAIL" "$LOG" && echo "both benches pass"
grep -E "^PASS|^FAIL|^RESULT|rewrite margin|contract:|run of 14 ops|images|IMG 19" "$LOG"

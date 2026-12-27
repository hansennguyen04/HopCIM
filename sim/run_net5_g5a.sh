#!/usr/bin/env bash
# G5 (a) of docs/NET5_GATES.md: in a GCONV build the four earlier networks give their frozen outputs and cycles. A copy of rtl/ in which the
# endpoint's SEQ_GCONV defaults to 1 (no other change) is built into each earlier bench in the board's configuration (S, depthwise unit,
# second network, SEQ_DENSE = 1): ResNet8 on 20 images (155,814), the keyword DS-CNN on 20 clips (67,789), anomaly detection (2,756, every
# layer of its 20 windows), DNN-S (990, every layer of its 20 inputs).   sim/run_net5_g5a.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
source "$HOME/APlus_Project/planenest/hw/xheep_env.sh" >/dev/null
PKG="$HOME/APlus_Project/planenest/hw/x-heep/hw/core-v-mini-mcu/include/xheep_obi_pkg.sv"
OBJ="$ROOT/sim/obj_g5a"; RUN="$OBJ/run"; LOG="$ROOT/sim/logs/net5_g5a.log"; PY="${PY:-$HOME/venvs/planenest/bin/python}"
rm -rf "$OBJ"; mkdir -p "$RUN/tb/net2_vec" "$OBJ/rtl"
cp "$ROOT"/rtl/* "$OBJ/rtl/"
sed -i "s/parameter bit          SEQ_GCONV = 1'b0,/parameter bit          SEQ_GCONV = 1'b1,/" "$OBJ/rtl/cim_endpoint.sv"
[ "$(diff "$ROOT/rtl/cim_endpoint.sv" "$OBJ/rtl/cim_endpoint.sv" | grep -c '^[<>]')" = 2 ] || { echo "the copy differs in more than SEQ_GCONV's default"; exit 1; }
for d in "$ROOT"/tb/*_vec; do [ "$(basename "$d")" = net2_vec ] || ln -sfn "$d" "$RUN/tb/$(basename "$d")"; done
( cd "$ROOT/model" && "$PY" gen_net2_vectors.py 20 0 "$RUN/tb/net2_vec" ) > /dev/null
RTL=(); for m in nor_flash cim_engine cim_fe mfcc_ded cim_log2fix16 cim_seq pdm_dec cim_audio cim_gseq cim_endpoint; do RTL+=("$OBJ/rtl/$m.sv"); done
verilator --lint-only -Wall -I"$OBJ/rtl" -GSEQ_S=1 -GSEQ_DWU=4 -GSEQ_NET2=1 -GSEQ_DENSE=1 "$PKG" "${RTL[@]}" --top-module cim_endpoint
for t in net2 seq ad dense; do
  P=(); case $t in seq) P=(-GS=1 -GDWU=4 -GDENSE=1);; net2) P=(-GDWU=4 -GDENSE=1);; dense) P=(-GGCONV=1);; esac
  verilator --binary --timing -Wno-fatal -j 8 -O2 --top-module tb_cim_$t ${P[@]+"${P[@]}"} -Mdir "$OBJ/$t" -MAKEFLAGS "OBJCACHE=" -I"$OBJ/rtl" -I"$ROOT/tb" \
    "$PKG" "${RTL[@]}" "$ROOT/tb/tb_cim_$t.sv" > "$OBJ/build_$t.log" 2>&1 || { tail -30 "$OBJ/build_$t.log"; exit 1; }
done
cd "$RUN"
{ echo "copy of rtl/ with SEQ_GCONV = 1 by default:"; sha256sum "${RTL[@]}" | sed "s#$OBJ/##"
  echo "== ResNet8"; "$OBJ/net2/Vtb_cim_net2" +NIMG=20 +IMG0=0
  echo "== keyword DS-CNN"; "$OBJ/seq/Vtb_cim_seq"
  echo "== anomaly detection"; "$OBJ/ad/Vtb_cim_ad"
  echo "== DNN-S"; "$OBJ/dense/Vtb_cim_dense" +PDIR=tb/net4_vec; } > "$LOG" 2>&1 || true
grep -E "^==|^PASS|^FAIL|^RESULT|run of 14 ops|IMG 19|^total|^AD1|^N2|cycles" "$LOG" | grep -v "^layer" | head -40
[ "$(grep -c '^PASS' "$LOG")" = 4 ] && ! grep -q "^FAIL" "$LOG" && echo "G5 (a): all four benches pass"

#!/usr/bin/env bash
# HopCIM-AP live-path bench (docs/HOPCIM_AP_GATES.md AP1/AP2): tb_cim_ap in cim_endpoint with SEQ_S, SEQ_DWU = 4, SEQ_AP.
#   run_ap_tb.sh [k, default 1] [AP_CTRL, default 1: gate; 3: gate and domains] [PDM clock divider, default 15] [pd]
#   pd (or PDSIM=1): +define+PD_SIM
#   HOPMON=1 binds tb/hop_monitor.sv; EC=1 binds tb/energy_counters.sv (AP counters); PDSIM=1 adds +define+PD_SIM
#   (power-off simulation and domain monitor, tb/ap_pd_sim.svh); extra defines in DEFS
# Vectors: python model/gen_ap_vectors.py (and gen_fe_vectors.py, gen_seq_vectors.py for the tiles and parameters).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
source "$HOME/APlus_Project/planenest/hw/xheep_env.sh" >/dev/null
PKG="$HOME/APlus_Project/planenest/hw/x-heep/hw/core-v-mini-mcu/include/xheep_obi_pkg.sv"
K="${1:-1}"; APC="${2:-1}"; DIV="${3:-15}"; [ "${4:-}" = pd ] && PDSIM=1
TAG="k${K}_c${APC}"; [ "$DIV" != 15 ] && TAG="${TAG}_div$DIV"
EXTRA=(); [ "${HOPMON:-0}" = 1 ] && { EXTRA+=("$ROOT/tb/hop_monitor.sv"); TAG="${TAG}_hm"; }
[ "${EC:-0}" = 1 ] && { EXTRA+=("$ROOT/tb/energy_counters.sv"); TAG="${TAG}_ec"; }
[ "${PDSIM:-0}" = 1 ] && { DEFS="${DEFS:-} +define+PD_SIM"; TAG="${TAG}_pd"; }
OBJ="$ROOT/sim/obj_ap_$TAG"
RTL=("$ROOT/rtl/nor_flash.sv" "$ROOT/rtl/cim_engine.sv" "$ROOT/rtl/cim_fe.sv" "$ROOT/rtl/mfcc_ded.sv" "$ROOT/rtl/cim_log2fix16.sv" "$ROOT/rtl/cim_seq.sv" "$ROOT/rtl/pdm_dec.sv" "$ROOT/rtl/cim_audio.sv" "$ROOT/rtl/cim_endpoint.sv")
echo "[lint] verilator -Wall cim_endpoint, SEQ_AP=1, PDM_CLKDIV=$DIV"
verilator --lint-only -Wall -I"$ROOT/rtl" -GPDM_CLKDIV=$DIV -GSEQ_S=1 -GSEQ_DWU=4 -GSEQ_AP=1 ${DEFS:-} "$PKG" "${RTL[@]}" --top-module cim_endpoint
echo "[build] testbench"
verilator --binary --timing -Wno-fatal -j 8 -O2 --top-module tb_cim_ap -GCLKDIV=$DIV -GNET_K=$K -GAPC=$APC ${DEFS:-} -Mdir "$OBJ" -MAKEFLAGS "OBJCACHE=" \
  -I"$ROOT/rtl" -I"$ROOT/tb" "$PKG" "${RTL[@]}" "$ROOT/tb/tb_cim_ap.sv" ${EXTRA[@]+"${EXTRA[@]}"} > "$ROOT/sim/logs/build_ap_$TAG.log" 2>&1 \
  || { tail -30 "$ROOT/sim/logs/build_ap_$TAG.log"; exit 1; }
echo "[run]"
cd "$ROOT"
"$OBJ/Vtb_cim_ap" | tee "$ROOT/sim/logs/ap_tb_$TAG.log"
grep -q "^PASS" "$ROOT/sim/logs/ap_tb_$TAG.log"

#!/usr/bin/env bash
# Copy of nor_work/soc_base.sh as run on 2026-12-27 (V10, deviation 13); changed only: NOR_WORK= override, OBJCACHE= set.
# A fresh reference for the original's SoC UART text (V10 extra check): the original at git archive 50aff35
# (nor_work/baseline_50aff35) in its own X-HEEP tree (nor_work/xheep_base, cloned from nor_work/xheep_nor, which holds the
# pinned X-HEEP commit), Verilator model "sim" (R6b), then the apps whose stored logs are older than their firmware.
set -uo pipefail
export OBJCACHE=    # no ccache on the build machine (env/tools.txt); the first run failed without it
W=${NOR_WORK:-$HOME/APlus_Project/nor_work}; B=$W/baseline_50aff35; X=$W/xheep_base
source $HOME/APlus_Project/planenest/hw/xheep_env.sh >/dev/null
[ -d $X ] || XHEEP_URL=$W/xheep_nor bash $B/xheep/setup.sh $X > $W/soc_base_setup.out 2>&1 || { echo "setup failed"; tail -20 $W/soc_base_setup.out; exit 1; }
readlink -f $X/hw/ip/hopcim
mkdir -p $W/soc_base
[ -x $W/soc_base/Vtestharness_cim ] || OUT=$W/soc_base bash $B/xheep/build.sh $X sim > $W/soc_base/build_sim.out 2>&1 || { echo "build failed"; tail -20 $W/soc_base/build_sim.out; exit 1; }
for app in "$@"; do
  cd $X && source .venv/bin/activate && make app PROJECT=$app TARGET=sim > $W/soc_base/$app.app.log 2>&1 || { echo "app $app failed"; continue; }
  mkdir -p $W/soc_base/work_$app && cp sw/build/main.hex $W/soc_base/work_$app/ && cd $W/soc_base/work_$app
  XHEEP_NO_TRACE=1 timeout 7200 $W/soc_base/Vtestharness_cim +firmware=main.hex > run.log 2>&1 || true
  cp uart0.log $W/soc_base/soc_${app}_cim.uart.log; echo "$app: $(grep -m1 -- '-> PASS\|-> FAIL' uart0.log)"
done

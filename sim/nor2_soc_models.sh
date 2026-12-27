#!/usr/bin/env bash
# Copy of nor_work/soc2.sh as run on 2026-12-27 for V10; changed only so it runs from any checkout and without ccache.
# V10 for version 2: the three Verilator SoC models from the X-HEEP tree of this worktree, one after another (they share the
# tree's build directory), then the 15 app runs of N9. Version 1's models are kept in nor_work/soc_v1.
set -uo pipefail
cd "$(dirname "$0")/.."
export OBJCACHE=    # no ccache on the build machine (env/tools.txt)
X=$HOME/APlus_Project/nor_work/xheep_nor
for v in sim-s sim sim-ded; do
  echo "build $v $(date +%T)"; OUT=$HOME/APlus_Project/nor_work/soc bash xheep/build.sh $X $v > $HOME/APlus_Project/nor_work/soc/build_$v.out 2>&1 || { echo "build $v FAILED"; tail -20 $HOME/APlus_Project/nor_work/soc/build_$v.out; exit 1; }
done
ls -la $HOME/APlus_Project/nor_work/soc
echo "runs $(date +%T)"; : > sim/logs/nor2_soc.log
echo "V10, $(date -u +%FT%TZ), branch $(git rev-parse --short HEAD) + worktree" >> sim/logs/nor2_soc.log
bash sim/run_nor_soc.sh cim_s cim_smoke hopcim_seq hopcim_stream
bash sim/run_nor_soc.sh cim cim_smoke hopcim_fe hopcim_fe_irq hopcim_mfcc hopcim_net hopcim_net1 hopcim_seq hopcim_stream
bash sim/run_nor_soc.sh ded hopcim_fe_ded hopcim_fe_irq_ded hopcim_seq hopcim_stream_ded
echo "done $(date +%T)"

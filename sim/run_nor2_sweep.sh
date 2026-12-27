#!/usr/bin/env bash
# The original's layer-shape sweep (W1-W3) and its six broken sequencers (W4) on version 2 (docs/nor/NOR2_GATES.md §3, "also run
# again"). Bench: tb/nor_gseq_x.sv (version 1's deviation 11: tb/indep's bench with the weight writes waiting for the flash's
# ready; tb/indep itself is only read). Worlds: the original's planenest/hw/jobs_net5/sweep/worlds (model/gseq_sweep.py sweep).
#   sim/run_nor2_sweep.sh runs      the 12 worlds on 3 cores (p1: the 10 small worlds; p2, p3: programs_1, programs_2)
#   sim/run_nor2_sweep.sh check     gseq_sweep.py check on all 12, cmp of every .cyc file with the original's, tb/indep hashes
#   sim/run_nor2_sweep.sh mut <letters> <cores>   run_sweep_mutants.py, one letter per core (e.g. mut abcdef 0-5)
#   sim/run_nor2_sweep.sh mutcheck  each mutant's line against the original's (jobs_net5/sweep/mut_<x>.out)
# Output in $NOR_WORK/sweep2; log sim/logs/nor2_sweep.log (runs, check) and sim/logs/nor2_sweep_mutants.log (mutcheck).
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
W="${NOR_WORK:-$HOME/APlus_Project/nor_work}/sweep2"; J="$HOME/APlus_Project/planenest/hw/jobs_net5/sweep"; PY="$HOME/venvs/kwsgate/bin/python"
source "$HOME/APlus_Project/planenest/hw/xheep_env.sh" >/dev/null 2>&1; export TB="$ROOT/tb/nor_gseq_x.sv"
LOG="$ROOT/sim/logs/nor2_sweep.log"; mkdir -p "$W"
case "${1:-}" in
  runs)
    { echo "== sweep W1-W3, version 2, runs started $(date -u +%FT%TZ), $(git rev-parse --short HEAD) + worktree"
      sha256sum rtl/cim_gseq.sv rtl/nor_flash.sv rtl/cim_engine.sv tb/nor_gseq_x.sv tb/indep/*; } >> "$LOG"
    ( date -u +%FT%TZ; time taskset -c 8 bash sim/run_gseq_x.sh "$W/p1" "$J"/worlds/dense* "$J"/worlds/general* ) > "$W/p1.out" 2>&1 &
    ( date -u +%FT%TZ; time taskset -c 9 bash sim/run_gseq_x.sh "$W/p2" "$J/worlds/programs_1" ) > "$W/p2.out" 2>&1 &
    ( date -u +%FT%TZ; time taskset -c 14 bash sim/run_gseq_x.sh "$W/p3" "$J/worlds/programs_2" ) > "$W/p3.out" 2>&1 &
    wait ;;
  check)
    mkdir -p "$W/all"; cp "$W"/p[123]/*.cyc "$W"/p[123]/*.log "$W/all/"
    { echo "== check $(date -u +%FT%TZ)"; echo "tb/indep:"; sha256sum tb/indep/*
      ( cd "$ROOT" && for f in tb/indep/*; do echo "$f: $(git diff --quiet 50aff35 -- "$f" && echo unchanged since 50aff35 || echo CHANGED)"; done )
      echo "bench results:"; for f in "$W"/all/*.log; do echo "$(basename "$f" .log): $(grep -E 'programs, .* bytes compared' "$f")"; done
      for p in 1 2 3; do echo "p$p: $(grep -E '^real' "$W/p$p.out")"; grep -E "^[a-z0-9_]+: " "$W/p$p.out" | sed -E 's/^/  /'; done
      echo "gseq_sweep.py check:"; "$PY" model/gseq_sweep.py check "$W/all" 2>&1 | tail -8
      n=0; d=0; for f in "$J"/out/*.cyc; do n=$((n+1)); cmp -s "$f" "$W/all/$(basename "$f")" || { d=$((d+1)); echo "  differs: $(basename "$f")"; }; done
      echo "cycle files: $n compared with the original's ($J/out), $d differ"; } 2>&1 | tee -a "$LOG" ;;
  mut)
    L="$2"; read -r -a C <<< "$(echo "$3" | tr ',' ' ')"; [ "${#C[@]}" = 1 ] && [[ "${C[0]}" == *-* ]] && C=($(seq "${C[0]%-*}" "${C[0]#*-}"))
    mkdir -p "$W/mut"; i=0
    for (( k=0; k<${#L}; k++ )); do x="${L:$k:1}"
      ( taskset -c "${C[$i]}" "$PY" sim/run_sweep_mutants.py "$J/worlds" "$W/mut" "$x" > "$W/mut/mut_$x.out" 2>&1 ) &
      i=$(( (i + 1) % ${#C[@]} ))
    done; wait ;;
  mutcheck)
    M="$ROOT/sim/logs/nor2_sweep_mutants.log"
    { echo "W4 on version 2 (run_sweep_mutants.py, TB=tb/nor_gseq_x.sv), $(date -u +%FT%TZ): the branch's line against the original's ($J/mut_<x>.out)"
      for x in a b c d e f; do o=$(grep "^($x)" "$J/mut_$x.out"); b=$(grep "^($x)" "$W/mut/mut_$x.out")
        [ -n "$b" ] && [ "$o" = "$b" ] && echo "($x) identical: $b" || { echo "($x) DIFFERS"; echo "  original: $o"; echo "  branch:   $b"; }; done
      echo "W4 lines: original $(cat "$J"/mut_[a-f].out | grep -c '^W4 FAIL') FAIL, $(cat "$J"/mut_[a-f].out | grep -c '^W4 PASS') PASS; branch $(cat "$W"/mut/mut_[a-f].out | grep -c '^W4 FAIL') FAIL, $(cat "$W"/mut/mut_[a-f].out | grep -c '^W4 PASS') PASS"
      echo "tb/indep after the mutant runs:"; for f in tb/indep/*; do echo "$f: $(git diff --quiet 50aff35 -- "$f" && echo unchanged since 50aff35 || echo CHANGED)"; done; } | tee "$M" ;;
  *) sed -n 2,11p "$0"; exit 2 ;;
esac

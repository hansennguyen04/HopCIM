#!/usr/bin/env bash
# V6, network mutants (docs/nor/NOR2_GATES.md): every verdict line of the branch's mutant runs (sim/logs/nor2_net_<x>mut.out,
# from sim/run_nor_networks.sh) against the same scripts on the original at 50aff35 (sim/logs/nor_base_<x>.out, from
# sim/run_nor_base_mutants.sh, version 1, deviation 12; the original is unchanged, so they are not run again).
# Verdict lines: those with caught/CAUGHT/PASS/FAIL. Writes sim/logs/nor2_mutant_compare.log.
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; L="$ROOT/sim/logs"; OUT="$L/nor2_mutant_compare.log"
pick() { grep -E "caught|CAUGHT|PASS|FAIL" "$1" | sed 's/ - S i m u l a t i o n .*//' | grep -vE "^%|^- Verilator|walltime"; }   # a verdict line may carry Verilator's report after it
{ echo "V6, network mutants: the branch (sim/logs/nor2_net_<x>mut.out) against the original at 50aff35 (sim/logs/nor_base_<x>.out), $(date -u +%FT%TZ)"
  for x in net4 net5 ad net2 ap; do
    a="$L/nor_base_$x.out"; b="$L/nor2_net_${x}mut.out"
    [ -s "$b" ] || { echo "$x: NO OUTPUT ($b)"; continue; }
    if diff <(pick "$a") <(pick "$b") > /dev/null; then echo "$x: identical verdict lines ($(pick "$a" | wc -l)), error counts included"
    else
      echo "$x: lines differ:"; diff <(pick "$a" | cut -c1-200) <(pick "$b" | cut -c1-200)
      echo "$x: verdict words: original $(pick "$a" | grep -oE 'NOT CAUGHT|NOT caught|CAUGHT|caught|PASS|FAIL' | tr '\n' ' ')"
      echo "$x: verdict words: branch   $(pick "$b" | grep -oE 'NOT CAUGHT|NOT caught|CAUGHT|caught|PASS|FAIL' | tr '\n' ' ')"
    fi
    if [ "$x" = ap ]; then                            # the first error's cycle, branch minus original, per mutant line
      d=$(paste -d' ' <(pick "$a" | grep -o "at cycle [0-9]*" | cut -d' ' -f3) <(pick "$b" | grep -o "at cycle [0-9]*" | cut -d' ' -f3) | awk '{printf "%s%d", (NR > 1 ? ", " : ""), $2 - $1}')
      echo "ap: the first error comes later on the branch by: $d cycles (V13: the weight loading is 343,452 idle cycles longer)"
    fi
  done; } | tee "$OUT"

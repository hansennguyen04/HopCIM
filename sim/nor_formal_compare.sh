#!/usr/bin/env bash
# N6: compares the verdict lines of the four proof sets on the branch (sim/logs/nor_formal_<x>.log) with the original's logs
# (sim/logs/formal_<x>.log, from 50aff35). Solver times, dates and file hashes are removed first; every other line that
# states a verdict, a count or a counterexample is compared as it is.   sim/nor_formal_compare.sh   writes sim/logs/nor_formal_compare.log
cd "$(dirname "$0")/.." || exit 1
LOG=sim/logs/nor_formal_compare.log
keep() { grep -E "^== |Status|assert|assume|PASS|FAIL|caught|cycle|runs|steps|Reached|longest|differ|exact|equal|wrong|counterexample|proved" "$1" \
         | grep -vE "^[0-9a-f]{64}  " | sed -E 's/##   [0-9]+:[0-9]+:[0-9]+  //; s/ in [0-9.]+ ?s\b//g; s/\(?[0-9.]+ s\)?$//; s/; slowest [0-9.]+ s( \([^)]*\))?; [0-9]+ s in all//'; }
{
  echo "N6: verdict lines, original (sim/logs/formal_<x>.log) against the branch (sim/logs/nor_formal_<x>.log), $(date -u +%FT%TZ)"
  for x in proof count net2 seq; do
    a=sim/logs/formal_$x.log; b=sim/logs/nor_formal_$x.log
    if [ ! -s "$b" ]; then echo "$x: no branch log"; continue; fi
    if diff <(keep "$a") <(keep "$b") > /dev/null; then echo "$x: all $(keep "$a" | wc -l) verdict lines identical"
    else echo "$x: lines that differ (< original, > branch):"; diff <(keep "$a") <(keep "$b") | grep -E "^[<>]" | cut -c1-220; fi
  done
} | tee "$LOG"

#!/usr/bin/env bash
# Gate N1 (docs/nor/NOR_GATES.md): fingerprint of the original HopCIM's main worktree, made exactly as
# docs/nor/baseline_fingerprint.txt was at the start (2026-12-26), and compared with it (every line but the date).
#   sim/nor_fingerprint.sh [main worktree, default ~/APlus_Project/hopcim]    writes sim/logs/nor_fingerprint.txt
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; MAIN="${1:-$HOME/APlus_Project/hopcim}"; OUT="$ROOT/sim/logs/nor_fingerprint.txt"
cd "$MAIN" && { echo "# main worktree fingerprint, $(date -u +%FT%TZ)"; echo "HEAD $(git rev-parse HEAD)"; echo "## git status --porcelain"; git status --porcelain; echo "## sha256 of tracked files at HEAD (git ls-files -s, blob ids)"; git ls-files -s | sha256sum; echo "## sha256 of modified tracked files' working copies"; git diff --name-only | xargs sha256sum; echo "## sha256 over all untracked files (paths + contents)"; git ls-files --others --exclude-standard -z | sort -z | xargs -0 sha256sum | sha256sum; echo "## bitstreams"; sha256sum ~/APlus_Project/planenest/hw/bitstreams/*.bit | sed "s#$HOME#~#"; } > "$OUT"
if diff <(tail -n +2 "$ROOT/docs/nor/baseline_fingerprint.txt") <(tail -n +2 "$OUT"); then echo "N1: PASS, the main worktree's fingerprint equals the one taken at the start ($(wc -l < "$OUT") lines)"
else echo "N1: FAIL, the main worktree changed (diff above)"; exit 1; fi

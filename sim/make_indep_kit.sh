#!/usr/bin/env bash
# The folder given to an independent implementer (docs/INDEP_GATES.md). It must hold nothing of HopCIM's sequencer and no cycle count.
#   make_indep_kit.sh <new directory>
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; K="$(realpath -m "$1")"
[ ! -e "$K" ] || { echo "$K exists"; exit 1; }
mkdir -p "$K"
cp "$ROOT/docs/SEQ_SPEC.md" "$ROOT/tb/indep/COVER_SHEET.md" "$ROOT/rtl/cim_engine.sv" "$ROOT/tb/indep/tb_gseq_x.sv" "$K"
(cd "$ROOT" && ~/venvs/kwsgate/bin/python model/gseq_sweep.py practice "$K/practice")
echo "# Questions and answers" > "$K/questions.md"
python3 - "$ROOT/tb/indep/gseq_x_ref.sv" "$K/gseq_x.sv" <<'P'
import sys
s = open(sys.argv[1]).read(); h = s[s.index("module gseq_x"):s.index(");", s.index("res_i [16]")) + 2]
open(sys.argv[2], "w").write("// gseq_x: your implementation of SEQ_SPEC.md\n" + h + "\n\n  // ...\n\nendmodule\n")
P
cat > "$K/run.sh" <<'R'
#!/usr/bin/env bash
# Builds the bench with gseq_x.sv and runs the practice programs. Needs Verilator 5 or later.
set -euo pipefail; cd "$(dirname "$0")"
verilator --binary --timing -Wno-fatal -O3 --top-module tb_gseq_x -Mdir obj -MAKEFLAGS "OBJCACHE=" cim_engine.sv gseq_x.sv tb_gseq_x.sv > build.log 2>&1 || { tail -30 build.log; exit 1; }
./obj/Vtb_gseq_x +W=practice | grep -v '^- '
R
chmod +x "$K/run.sh"
if grep -rliE "cim_gseq|46,?002|2,?756|CNN-S|DNN-S|score_indep|contract_monitor|formal/" "$K" --include=*.md --include=*.sv --include=*.sh; then echo "LEAK: see the files above"; exit 1; fi
echo "kit in $K: $(ls "$K" | tr '\n' ' ')"

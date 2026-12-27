#!/bin/bash
# Rebuild and verify every illustration from the HopCIM sources (about 1 minute).
#   1. extract.py      runs the bit-exact golden and mapping models on real test clips  (planenest venv)
#   2. make_figures.py draws figures/*.svg|pdf|png from facts.py and the extracted data  (defines venv: matplotlib)
#   3. verify.py       checks every fact, every structural claim and every printed number (standard library)
set -euo pipefail
cd "$(dirname "$0")"
~/venvs/planenest/bin/python src/extract.py
~/venvs/defines/bin/python src/make_figures.py
python3 src/verify.py

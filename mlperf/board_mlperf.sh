#!/usr/bin/env bash
# Run hopcim_mlperf on the Nexys A7 and test it with MLPerf Tiny's own runner, or with mlperf/probe.py.
#   usage: [OPEN=1 | TFLM=1] mlperf/board_mlperf.sh <program.elf> <a|p|smoke> [bitstream]
#     a, p    MLCommons tiny benchmark/runner/main.py (unchanged), accuracy or performance mode, with
#             mlperf/devices_nexys.yaml; accuracy uses the runner's tests_accuracy.yaml, performance
#             mlperf/tests_performance_hopcim.yaml (the iteration count for a 10-s window); then
#             mlperf/check_session.py compares every reported output with the reference
#     smoke   mlperf/probe.py smoke 20 (20 inputs checked against the reference, then timed inferences)
#   OPEN=1    the open-division firmware: raw clips (mlperf_tiny/datasets_open), devices_nexys_open.yaml
#             (460,800 baud), tests_performance_hopcim_open.yaml, the open reference; the USB serial
#             port's low-latency flag is set for the run (mlperf/usb_latency.py) and cleared after it
#   TFLM=1    the CPU-only baseline (tflm_mlperf: TensorFlow Lite Micro on the CV32E20): closed-division
#             inputs and reference, devices_nexys_tflm.yaml (DUT name tflm-cpu), tests_performance_tflm.yaml,
#             default bitstream the 256 KiB S (xheep_nexys_bscan_cim128ks256k.bit); its counts: "tflm%"
# Programs the FPGA (OpenOCD, BSCANE2 flow, as freeze/board/board_run.sh), loads the ELF with GDB (it starts
# when loaded), runs the test on the USB UART, then reads the firmware's own counts ("hopcim%").
# Default bitstream: the baseline S at 15.36 MHz. Results: mlperf/runs/<stamp>_[open_]<mode>/.
# Requirements: board connected and powered, SW2 down (JTAG boot), Vivado Hardware Manager closed.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
HW="${HW:-$HOME/APlus_Project/planenest/hw}"; XH="$HW/x-heep"
[ $# -ge 2 ] || { sed -n '2,18p' "$0"; exit 1; }
DEFBIT="$HW/bitstreams/xheep_nexys_bscan_cim128ks.bit"; [ "${TFLM:-0}" = 1 ] && DEFBIT="$HW/bitstreams/xheep_nexys_bscan_cim128ks256k.bit"
ELF="$(readlink -f "$1")"; MODE="$2"; BIT="$(readlink -f "${3:-$DEFBIT}")"
UART="${UART:-/dev/ttyUSB1}"; PY="${PY:-$HOME/venvs/mlperf_tiny/bin/python}"
TINY="${TINY:-$HOME/APlus_Project/mlperf_tiny}"; RUNNER="$TINY/tiny/benchmark/runner"
GDB_PORT="${GDB_PORT:-3333}"; TELNET_PORT="${TELNET_PORT:-4444}"; TCL_PORT="${TCL_PORT:-6666}"
case "$MODE" in a|p|smoke) ;; *) echo "mode must be a, p or smoke"; exit 1;; esac
if [ "${OPEN:-0}" = 1 ]; then
    DATASETS="$TINY/datasets_open"; DEV="$HERE/devices_nexys_open.yaml"; PERF="$HERE/tests_performance_hopcim_open.yaml"
    OPT="--open"; TAG="open_"
elif [ "${TFLM:-0}" = 1 ]; then
    DATASETS="$TINY/energyrunner/datasets"; DEV="$HERE/devices_nexys_tflm.yaml"; PERF="$HERE/tests_performance_tflm.yaml"
    OPT="--tflm"; TAG="tflm_"
else
    DATASETS="$TINY/energyrunner/datasets"; DEV="$HERE/devices_nexys.yaml"; PERF="$HERE/tests_performance_hopcim.yaml"
    OPT=""; TAG=""
fi
source "$HW/xheep_env.sh" > /dev/null
OUT="$HERE/runs/$(date +%Y%m%d_%H%M%S)_$TAG$MODE"; mkdir -p "$OUT"
OCD=""; GDB=""
latency_off() { [ "$OPT" != --open ] || "$PY" "$HERE/usb_latency.py" off "$UART" >> "$OUT/usb_latency.txt" 2>&1; }
STATS="$OUT/hopcim_stats.txt"; [ "$OPT" != --tflm ] || STATS="$OUT/tflm_stats.txt"
trap 'kill $GDB $OCD 2>/dev/null; latency_off; echo; echo "interrupted: $OUT"; exit 130' INT TERM
lsusb | grep -q "0403:6010" || { echo "Nexys A7 (FTDI 0403:6010) not found on USB"; exit 1; }
[ -e "$UART" ] || { echo "$UART missing (try UART=/dev/ttyUSB0)"; exit 1; }
{ sha256sum "$ELF" "$BIT"; git -C "$TINY/tiny" log -1 --format="mlcommons/tiny %H"; git -C "$TINY/energyrunner" log -1 --format="eembc/energyrunner %H"; } > "$OUT/inputs.txt"

echo "[1/4] programming $(basename "$BIT")"
( cd "$XH" && openocd -c "gdb_port disabled" -c "telnet_port disabled" -c "tcl_port disabled" \
    -f tb/nexys-a7-program-fpga.cfg -c "pld load 0 $BIT" -c shutdown ) > "$OUT/program.log" 2>&1 \
  || { echo "programming failed, see $OUT/program.log"; exit 1; }
sleep 1
echo "[2/4] OpenOCD"
( cd "$XH" && exec openocd -c "gdb_port $GDB_PORT" -c "telnet_port $TELNET_PORT" -c "tcl_port $TCL_PORT" \
    -f tb/core-v-mini-mcu-nexys-bscan.cfg ) > "$OUT/openocd.log" 2>&1 & OCD=$!
sleep 4
echo "[3/4] GDB load"
riscv64-unknown-elf-gdb -batch -ex "set remotetimeout 2000" -ex "target remote localhost:$GDB_PORT" \
  -ex "load" -ex "continue" "$ELF" > "$OUT/gdb.log" 2>&1 & GDB=$!
for ((t = 0; t < 60; t++)); do grep -q "^Transfer rate" "$OUT/gdb.log" && break; sleep 1; done
grep -q "^Transfer rate" "$OUT/gdb.log" || { echo "the load did not finish: $OUT/gdb.log"; kill $GDB $OCD 2>/dev/null; exit 1; }
sleep 2

echo "[4/4] $TAG$MODE"
[ "$OPT" != --open ] || "$PY" "$HERE/usb_latency.py" on "$UART" > "$OUT/usb_latency.txt" 2>&1
rc=0
case "$MODE" in
  a) ( cd "$OUT" && "$PY" "$RUNNER/main.py" --dataset_path="$DATASETS" --device_list="$DEV" \
         --test_script="$RUNNER/tests_accuracy.yaml" --mode=a ) > "$OUT/runner.out" 2>&1 || rc=$? ;;
  p) ( cd "$OUT" && "$PY" "$RUNNER/main.py" --dataset_path="$DATASETS" --device_list="$DEV" \
         --test_script="$PERF" --mode=p ) > "$OUT/runner.out" 2>&1 || rc=$? ;;
  smoke) "$PY" "$HERE/probe.py" smoke 20 $OPT --port "$UART" > "$OUT/probe.out" 2>&1 || rc=$? ;;
esac
"$PY" "$HERE/probe.py" stats $OPT --port "$UART" > "$STATS" 2>&1
latency_off
kill $GDB $OCD 2>/dev/null; wait 2>/dev/null
echo "finished (exit $rc): $OUT"
CHK=""; [ "$OPT" != --open ] || CHK=--open    # the TFLM baseline is checked against the closed reference
if [ "$MODE" != smoke ]; then python3 "$HERE/check_session.py" "$OUT" $CHK > /dev/null 2>&1 || rc=1; fi
tail -n 12 "$OUT"/{probe.out,runner.out} 2>/dev/null | cut -c1-200
cat "$STATS" "$OUT"/sessions/*/check.txt 2>/dev/null
exit $rc

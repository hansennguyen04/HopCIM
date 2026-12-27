#!/usr/bin/env python3
"""How long the flow takes to give CNN-S's cycles, against RTL simulation of one inference giving the same number. Result, 2026-12-19
(flow_results/prediction_cost.json): the flow is NOT faster than RTL simulation. What it saves is writing the RTL first.
Protocol, fixed before the first timed run: wall-clock time of whole processes, one at a time, 5 runs each, median reported with minimum and maximum.
  flow_predict   python process: imports, parse the .tflite, predict every layer's cycles (no exactness check, no program written)
  flow_in_proc   the same without interpreter start and imports (parse + predict, inside the process)
  rtl_run        the compiled Verilator model: load the program, run one input (46,002 cycles), read the outputs
  rtl_build      verilator --binary of the same bench (once: it is minutes long and needed after every RTL change)
The FPGA build time is not measured here: it is read from the build's own log.
  ~/venvs/kwsgate/bin/python model/measure_prediction_cost.py [--build]"""
import json, os, re, statistics as st, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
MODEL = os.path.expanduser("~/APlus_Project/ml_zoo_kws/cnn_dnn_fec0bb5/cnn_s_quantized.tflite")
ONE = ("import sys,time; sys.path.insert(0,%r); import hopcim_flow as h; t=time.perf_counter(); L=h.map_gseq(h.parse(%r),'net5'); "
       "print(sum(l['cycles'] for l in L), time.perf_counter()-t)" % (HERE, MODEL))


def timed(cmd, n=5, **kw):
    t, out = [], None
    for _ in range(n):
        a = time.perf_counter(); out = subprocess.run(cmd, capture_output=True, text=True, check=True, cwd=ROOT, **kw); t.append(time.perf_counter() - a)
        yield t[-1], out.stdout


def summ(v):
    return dict(median_s=round(st.median(v), 4), min_s=round(min(v), 4), max_s=round(max(v), 4), n=len(v))


if __name__ == "__main__":
    res = dict(network="ARM CNN-S", cpu=next(l.split(":")[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")))
    r = list(timed([sys.executable, "-c", ONE]))
    res["cycles_flow"] = int(r[0][1].split()[0])
    res["flow_predict"], res["flow_in_proc"] = summ([a for a, _ in r]), summ([float(o.split()[1]) for _, o in r])
    shard = os.path.join(ROOT, "sim/net5_all_vec/real00")
    import tempfile, shutil
    d = tempfile.mkdtemp(); shutil.copy(os.path.join(shard, "in.hex"), d)
    r = list(timed(["sim/obj_net5/Vtb_cim_dense", "+PDIR=tb/net5_vec", f"+VDIR={d}", "+NWIN=1"]))
    res["cycles_rtl"] = int(re.search(r"cycles (\d+)\.\.", r[0][1]).group(1)); res["rtl_run"] = summ([a for a, _ in r])
    n = 200
    a = time.perf_counter(); subprocess.run(["sim/obj_net5/Vtb_cim_dense", "+PDIR=tb/net5_vec", f"+VDIR={d}", f"+NWIN={n}"], check=True, capture_output=True, cwd=ROOT)
    res["rtl_kcycles_per_s"] = round((n - 1) * 46002 / (time.perf_counter() - a - res["rtl_run"]["median_s"]) / 1e3, 1)
    shutil.rmtree(d)
    if "--build" in sys.argv:
        a = time.perf_counter()
        subprocess.run(["bash", "-c", """source ~/APlus_Project/planenest/hw/xheep_env.sh >/dev/null; R=(); for m in cim_engine cim_fe mfcc_ded cim_log2fix16 cim_seq pdm_dec cim_audio cim_gseq cim_endpoint; do R+=(rtl/$m.sv); done
verilator --binary --timing -Wno-fatal -j 4 -O2 --top-module tb_cim_dense -GGCONV=1 -Mdir sim/obj_cost -MAKEFLAGS "OBJCACHE=" -Irtl ~/APlus_Project/planenest/hw/x-heep/hw/core-v-mini-mcu/include/xheep_obi_pkg.sv "${R[@]}" tb/tb_cim_dense.sv"""],
                       check=True, capture_output=True, cwd=ROOT)
        res["rtl_build"] = dict(once_s=round(time.perf_counter() - a, 1), jobs=4)
    json.dump(res, open(os.path.join(HERE, "flow_results", "prediction_cost.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))

#!/usr/bin/env python3
"""Broken variants of HopCIM-AP (docs/HOPCIM_AP_GATES.md AP1 (a)-(g)): each is built into tb_cim_ap and must be caught,
i.e. the bench does not print PASS (a wrong decision, logit, tracker value, count, an extra or missing interrupt, an
overrun, a PD_SIM monitor stop, or a hang).
  python3 sim/run_ap_mutants.py [letters, default all] [parallel jobs, default 2]    (needs model/gen_ap_vectors.py)"""
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(R, "sim", "ap_mut")
# letter: (description, file, original text, broken text, k, AP_CTRL, extra verilator defines)
MUT = {
    "c": ("the gate compares the previous hop's window maximum (checked at W_PUSH)", "rtl/cim_seq.sv",
          "AP && ap_q && (ws == W_LOG) && (w_n == 7'd0) &&", "AP && ap_q && (ws == W_PUSH) &&", 1, 1, ""),
    "d": ("the tracker's down step is 1 x st", "rtl/cim_audio.sv",
          "18'(AP_DOWN) * {2'b00, f_st}", "18'(1) * {2'b00, f_st}", 1, 1, ""),
    "e": ("a skipped decision sets pend", "rtl/cim_audio.sv",
          "if (AP && seq_skip_i) nskip <= nskip + 16'd1;",
          "if (AP && seq_skip_i) begin nskip <= nskip + 16'd1; pend_o <= 1'b1; end", 1, 1, ""),
    # step P: domains on, with the power-off simulation and the monitor (+define+PD_SIM)
    "a": ("PD_ACT released one cycle before the network's last ACT access (L8, position 124: chunk 8 of 9)",
          "rtl/cim_endpoint.sv", "assign d_rel[D_AD]  = seq_done;",
          "assign d_rel[D_AD]  = seq_done || ((i_seq.lay == 4'd8) && i_seq.g_req && i_seq.g_lastv && "
          "(i_seq.g_k == i_seq.g_ncm1 - 6'd1));", 1, 3, "+define+PD_SIM"),
    "b": ("the front-end starts at its request, without the W wait", "rtl/cim_endpoint.sv",
          "assign rdy_fe_all  = !dom_en || (d_rdy[D_FE] && d_rdy[D_CIM]);", "assign rdy_fe_all  = 1'b1;", 1, 3,
          "+define+PD_SIM"),
    "f": ("the logits in PD_SEQ", "rtl/cim_seq.sv",
          "  always_ff @(posedge clk_i or negedge rst_ni) begin\n    if (!rst_ni) begin\n      for (int i = 0; i < 16; i++) logit[i] <= 8'd0;",
          "  always_ff @(posedge clk_i or negedge rst_seq_ni) begin\n    if (!rst_seq_ni) begin\n      for (int i = 0; i < 16; i++) logit[i] <= 8'd0;",
          1, 3, "+define+PD_SIM"),
    "g": ("the lraw output buffer in PD_FE", None, None, None, 1, 3, "+define+PD_SIM +define+AP_MUT_G"),
}


def one(letter):
    name, f, a, b, k, apc, defs = MUT[letter]
    d = os.path.join(S, "m" + letter)
    shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(os.path.join(R, "rtl"), os.path.join(d, "rtl"))
    shutil.copytree(os.path.join(R, "tb"), os.path.join(d, "tb"), ignore=shutil.ignore_patterns("*vec*"))
    for v in ("fe_vec", "seq_vec", "ap_vec"):
        os.symlink(os.path.join(R, "tb", v), os.path.join(d, "tb", v))
    if f is not None:                                   # (g) is a PD_SIM classification: a define, no RTL text
        src = open(os.path.join(R, f)).read()
        assert src.count(a) == 1, (letter, src.count(a))
        open(os.path.join(d, f), "w").write(src.replace(a, b))
    rtl = " ".join(f"$R/{m}.sv" for m in ("nor_flash", "cim_engine", "cim_fe", "mfcc_ded", "cim_log2fix16", "cim_seq", "pdm_dec",
                                          "cim_audio", "cim_endpoint"))
    cmd = f"""cd {d}; source $HOME/APlus_Project/planenest/hw/xheep_env.sh >/dev/null 2>&1
PKG=$HOME/APlus_Project/planenest/hw/x-heep/hw/core-v-mini-mcu/include/xheep_obi_pkg.sv; R={d}/rtl
verilator --binary --timing -Wno-fatal -j 4 -O2 --top-module tb_cim_ap -GNET_K={k} -GAPC={apc} {defs} -Mdir {d}/obj \
  -MAKEFLAGS OBJCACHE= -I$R -I{d}/tb $PKG {rtl} {d}/tb/tb_cim_ap.sv > build.log 2>&1 || echo BUILD_FAILED >> build.log
timeout 900 ./obj/Vtb_cim_ap > run.log 2>&1 || echo 'TIMEOUT_OR_ERROR' >> run.log"""
    subprocess.run(["bash", "-c", cmd], capture_output=True, text=True)
    log = open(os.path.join(d, "run.log")).read() if os.path.exists(os.path.join(d, "run.log")) else ""
    built = "BUILD_FAILED" not in open(os.path.join(d, "build.log")).read()
    caught = built and ("PASS" not in log.split("\n"))
    why = [l for l in log.split("\n") if l.startswith(("ERROR", "DECISION", "PD_SIM", "RESULT", "TIMEOUT"))][:3]
    return letter, name, built, caught, why


def main():
    letters = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != "all" else "".join(sorted(MUT))
    jobs = int(sys.argv[2]) if len(sys.argv) > 2 else 2
    os.makedirs(S, exist_ok=True)
    ok = True
    with ThreadPoolExecutor(jobs) as ex:
        for letter, name, built, caught, why in ex.map(one, letters):
            ok &= built and caught
            print(f"({letter}) {name}: {'CAUGHT' if caught else ('BUILD FAILED' if not built else 'NOT CAUGHT')}  {why}",
                  flush=True)
    print("all caught" if ok else "NOT all caught")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

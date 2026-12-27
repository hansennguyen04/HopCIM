#!/usr/bin/env python3
"""Talk to hopcim_mlperf (or the CPU-only tflm_mlperf) on the board directly, with the runner's own protocol,
outside the runner.

  smoke [N]   name and profile; the first N official inputs (default 20) loaded as the runner loads them
              (db load, 31-byte db chunks), infer 1 0, results compared with mlperf/reference_kws01.json;
              then 2,000 inferences timed by the board (m-lap-us), whose last result is checked too
  clock [S]   the board's clock against this host's over S seconds (timestamp% every 10 s)
  stats       the firmware's own counts (the "hopcim%" command; "tflm%" with --tflm)
--open: the open-division firmware (raw 16,000-sample clips from mlperf_tiny/datasets_open, compared with
mlperf/reference_open_kws01.json, 460,800 baud; 200 timed inferences instead of 2,000).
--tflm: the CPU-only baseline (tflm_mlperf: TensorFlow Lite Micro on the CV32E20, seconds per inference), with
the closed-division inputs and reference; 3 timed inferences instead of 2,000.
  ~/venvs/mlperf_tiny/bin/python mlperf/probe.py smoke 20 [--open] [--port /dev/ttyUSB1]
"""
import argparse
import json
import os
import sys
import time

import serial

HERE = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(HERE, "reference_kws01.json")
DATASET = os.path.join(HERE, "..", "..", "mlperf_tiny", "energyrunner", "datasets", "kws01")
REF_OPEN = os.path.join(HERE, "reference_open_kws01.json")
DATASET_OPEN = os.path.join(HERE, "..", "..", "mlperf_tiny", "datasets_open", "kws01")


def decode(text):
    """'0.ddd' as th_results prints it (floor of 1000 (q + 128) / 256) -> the int8 softmax value q."""
    t = int(text.split(".")[1])
    k = [k for k in range(256) if k * 1000 // 256 == t]
    assert len(k) == 1, text
    return k[0] - 128


def parse_results(lines):
    for line in lines:
        if line.startswith("m-results-["):
            return [decode(v) for v in line[len("m-results-["):-1].split(",")]
    return None


class Dut:
    def __init__(self, port, baud=115200):
        self.s = serial.Serial(port, baud, timeout=0.05)
        self.s.reset_input_buffer()

    def command(self, cmd, timeout=10.0, stamp=False):
        """send cmd%, return the lines up to m-ready (with their host arrival times if stamp)"""
        self.s.write((cmd + "%").encode())
        lines, buf, t_end = [], b"", time.monotonic() + timeout
        while time.monotonic() < t_end:
            buf += self.s.read(self.s.in_waiting or 1)          # returns as soon as anything has arrived
            while b"\n" in buf:
                raw, buf = buf.split(b"\n", 1)
                line = raw.decode(errors="replace").strip("\r\0")
                if line:
                    lines.append((time.monotonic(), line) if stamp else line)
                    if line == "m-ready":
                        return lines
        raise RuntimeError(f"no m-ready after {cmd!r}: {lines}")

    def load(self, data, chunk=31):
        self.command(f"db load {len(data)}")
        for i in range(0, len(data), chunk):
            r = self.command("db " + "".join(f"{b:02x}" for b in data[i:i + chunk]))
        return r


def smoke(d, n, ref_path=REF, dataset=DATASET, n_timed=2000, t_infer=10.0):
    ref = json.load(open(ref_path))["inputs"]
    for cmd in ("name", "profile"):
        print(cmd, "->", d.command(cmd))
    bad = 0
    for e in ref[:n]:
        d.load(open(os.path.join(dataset, e["file"]), "rb").read())
        got = parse_results(d.command("infer 1 0", timeout=t_infer))
        ok = got == e["softmax"]
        bad += not ok
        print(f"{e['file']}: {'exact' if ok else 'DIFFERS'}  board {got}" + ("" if ok else f"  reference {e['softmax']}"))
    print(f"{n} inputs: {n - bad} exact, {bad} differ")
    lines = d.command(f"infer {n_timed} 0", timeout=max(60.0, n_timed * t_infer))
    u0, u1 = [int(l.split("-")[-1]) for l in lines if l.startswith("m-lap-us-")]
    print(f"{n_timed} inferences: {(u1 - u0) / 1e6:.4f} s by the board's clock, {(u1 - u0) / n_timed:.1f} us per inference")
    got = parse_results(lines)
    print(f"results after {n_timed} inferences:", "exact" if got == ref[n - 1]["softmax"] else f"DIFFER {got}")
    return bad + (got != ref[n - 1]["softmax"])


def clock(d, seconds, step=10.0):
    """The board's microseconds (th_timestamp, read when the command arrives) against this host's monotonic
    clock, stamped just before each command is sent; a line fitted through the pairs gives the ratio."""
    pts = []
    t_start = time.monotonic()
    while True:
        t = time.monotonic()
        lines = d.command("timestamp")
        us = [int(l.split("-")[-1]) for l in lines if l.startswith("m-lap-us-")][0]
        pts.append((t - t_start, us / 1e6))
        if t - t_start >= seconds:
            break
        time.sleep(step - (time.monotonic() - t) % step)
    import numpy as np
    h, b = np.array(pts).T
    slope, icpt = np.polyfit(h, b, 1)
    resid = b - (slope * h + icpt)
    print(f"clock check: {len(pts)} timestamps over {h[-1]:.1f} s of host time; board/host = {slope:.7f} "
          f"({(slope - 1) * 1e6:+.0f} ppm), residuals within {1e3 * np.abs(resid).max():.2f} ms")
    return 0 if abs(slope - 1) < 200e-6 else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["smoke", "clock", "stats"])
    ap.add_argument("n", nargs="?", type=int, default=20, help="smoke: inputs; clock: seconds")
    ap.add_argument("--port", default="/dev/ttyUSB1")
    ap.add_argument("--open", action="store_true", help="the open-division firmware and inputs")
    ap.add_argument("--tflm", action="store_true", help="the CPU-only baseline firmware (tflm_mlperf)")
    a = ap.parse_args()
    d = Dut(a.port, 460800 if a.open else 115200)
    if a.what == "smoke":
        if a.open:
            bad = smoke(d, a.n, REF_OPEN, DATASET_OPEN, 200)
        elif a.tflm:
            bad = smoke(d, a.n, n_timed=3, t_infer=60.0)
        else:
            bad = smoke(d, a.n)
    else:
        bad = clock(d, a.n) if a.what == "clock" else 0
    for line in d.command("tflm" if a.tflm else "hopcim"):
        print(line)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

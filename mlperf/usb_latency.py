#!/usr/bin/env python3
"""Set or clear the low-latency flag of a USB serial port (Linux; the FTDI driver then uses a 1-ms latency
timer instead of 16 ms), through pyserial's set_low_latency_mode (the TIOCSSERIAL ioctl; no root needed for
this flag). The driver keeps the setting after the port is closed, so the runner, which opens the port
itself, then gets replies within about 1 ms instead of 16 ms. It changes no timed number: th_infer is timed
on the board. Prints the driver's latency_timer before and after.

  ~/venvs/mlperf_tiny/bin/python mlperf/usb_latency.py on|off [/dev/ttyUSB1]
"""
import os
import sys

import serial


def timer(port):
    p = f"/sys/bus/usb-serial/devices/{os.path.basename(port)}/latency_timer"
    return open(p).read().strip() if os.path.exists(p) else "?"


def main():
    on = sys.argv[1] == "on"
    port = sys.argv[2] if len(sys.argv) > 2 else "/dev/ttyUSB1"
    before = timer(port)
    with serial.Serial(port) as s:
        s.set_low_latency_mode(on)
    print(f"{port}: low latency {'on' if on else 'off'}; latency_timer {before} ms -> {timer(port)} ms")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Lightweight per-node CPU / network sampler (no dependencies, reads /proc).

Usage: python3 monitor.py <output.csv> [interval_sec=1]
Writes one line per interval:  unix_ts,cpu_pct,rx_MBps,tx_MBps
  cpu_pct  - whole-machine CPU busy % (0-100, all cores)
  rx/tx    - MB/s on the experiment interface (the one with a 10.10.x.x IP),
             or the sum of all non-loopback interfaces if not found.
Stops on SIGTERM / SIGINT.
"""
import signal
import subprocess
import sys
import time

out_path = sys.argv[1]
interval = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0


def find_iface():
    try:
        out = subprocess.run(["ip", "-o", "-4", "addr", "show"], capture_output=True, text=True).stdout
        for line in out.splitlines():
            parts = line.split()
            if len(parts) > 3 and parts[3].startswith("10.10."):
                return parts[1]
    except Exception:
        pass
    return None


IFACE = find_iface()


def read_cpu():
    with open("/proc/stat") as f:
        v = [int(x) for x in f.readline().split()[1:]]
    idle = v[3] + (v[4] if len(v) > 4 else 0)  # idle + iowait
    return sum(v[:8]), idle


def read_net():
    rx = tx = 0
    with open("/proc/net/dev") as f:
        for line in f.readlines()[2:]:
            name, data = line.split(":", 1)
            name = name.strip()
            if name == "lo" or (IFACE and name != IFACE):
                continue
            d = data.split()
            rx += int(d[0])
            tx += int(d[8])
    return rx, tx


running = True


def stop(*_):
    global running
    running = False


signal.signal(signal.SIGTERM, stop)
signal.signal(signal.SIGINT, stop)

with open(out_path, "w") as f:
    f.write(f"# iface={IFACE or 'all'}\n")
    t0, (tot0, idle0), (rx0, tx0) = time.time(), read_cpu(), read_net()
    while running:
        time.sleep(interval)
        t1, (tot1, idle1), (rx1, tx1) = time.time(), read_cpu(), read_net()
        dt = t1 - t0
        dtot = tot1 - tot0
        cpu = 100.0 * (dtot - (idle1 - idle0)) / dtot if dtot > 0 else 0.0
        f.write(f"{t1:.2f},{cpu:.1f},{(rx1 - rx0) / dt / 1e6:.3f},{(tx1 - tx0) / dt / 1e6:.3f}\n")
        f.flush()
        t0, tot0, idle0, rx0, tx0 = t1, tot1, idle1, rx1, tx1

#!/usr/bin/env python3
"""Lightweight per-node CPU / network sampler (no dependencies, reads /proc).

Outputs:
  Line 1: # iface=<iface>
  Line 2: timestamp,cpu_total,rx_MBps,tx_MBps,cpu0,cpu1,cpu2,...
Records every individual core's CPU usage percentage (cpu0, cpu1, ...)
alongside overall CPU and network traffic.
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


def read_all_cpus():
    """Returns a dict of cpu_name -> (total_ticks, idle_ticks)."""
    cpus = {}
    with open("/proc/stat") as f:
        for line in f:
            if not line.startswith("cpu"):
                break
            parts = line.split()
            name = parts[0]
            v = [int(x) for x in parts[1:]]
            idle = v[3] + (v[4] if len(v) > 4 else 0)
            cpus[name] = (sum(v[:8]), idle)
    return cpus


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
    t0 = time.time()
    prev_cpus = read_all_cpus()
    rx0, tx0 = read_net()
    
    # Core names sorted: cpu0, cpu1, cpu2, ...
    core_names = sorted([k for k in prev_cpus.keys() if k != "cpu"], key=lambda x: int(x.replace("cpu", "")))
    header = "timestamp,cpu_total,rx_MBps,tx_MBps," + ",".join(core_names) + "\n"
    f.write(header)
    f.flush()

    while running:
        time.sleep(interval)
        t1 = time.time()
        curr_cpus = read_all_cpus()
        rx1, tx1 = read_net()
        dt = t1 - t0
        
        # Total CPU
        tot0, idle0 = prev_cpus.get("cpu", (0, 0))
        tot1, idle1 = curr_cpus.get("cpu", (0, 0))
        dtot = tot1 - tot0
        cpu_total = 100.0 * (dtot - (idle1 - idle0)) / dtot if dtot > 0 else 0.0
        
        # Per-core CPU
        core_pcts = []
        for c in core_names:
            c_tot0, c_idle0 = prev_cpus.get(c, (0, 0))
            c_tot1, c_idle1 = curr_cpus.get(c, (0, 0))
            c_dtot = c_tot1 - c_tot0
            pct = 100.0 * (c_dtot - (c_idle1 - c_idle0)) / c_dtot if c_dtot > 0 else 0.0
            core_pcts.append(f"{pct:.1f}")
        
        rx_rate = (rx1 - rx0) / dt / 1e6
        tx_rate = (tx1 - tx0) / dt / 1e6
        
        row = f"{t1:.2f},{cpu_total:.1f},{rx_rate:.3f},{tx_rate:.3f}," + ",".join(core_pcts) + "\n"
        f.write(row)
        f.flush()
        
        t0, prev_cpus, rx0, tx0 = t1, curr_cpus, rx1, tx1

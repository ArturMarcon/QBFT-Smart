#!/usr/bin/env python3
"""Plot latency x throughput curves from cloudlab/results/latency_throughput.csv.

One figure per mode (0 = PQC on view change, 1 = zero trust), one line per algorithm.
Repeated runs with the same (mode, algorithm, clients) are averaged.

Usage: python3 cloudlab/plot_latency_throughput.py [csv] [--lat avg|p50|p90|p99]
"""
import csv
import os
import sys
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
args = [a for a in sys.argv[1:] if not a.startswith("--")]
csv_path = args[0] if args else os.path.join(HERE, "results", "latency_throughput.csv")
lat_key = "avg"
if "--lat" in sys.argv:
    lat_key = sys.argv[sys.argv.index("--lat") + 1]

MODE_NAMES = {"0": "PQC on view change (MACs + signed proofs)", "1": "Zero trust (all requests signed)"}

# (mode, algo) -> clients -> list of (tput, lat)
data = defaultdict(lambda: defaultdict(list))
with open(csv_path) as f:
    for row in csv.DictReader(f):
        try:
            tput = float(row["client_ops_sec"])
            lat = float(row[f"lat_{lat_key}_ms"])
        except (ValueError, KeyError):
            continue  # FAILED run
        data[(row["mode"], row["algorithm"])][int(row["clients"])].append((tput, lat))

for mode in sorted({m for m, _ in data}):
    fig, ax = plt.subplots(figsize=(8, 5))
    for (m, algo) in sorted(k for k in data if k[0] == mode):
        pts = []
        for c in sorted(data[(m, algo)]):
            runs = data[(m, algo)][c]
            pts.append((sum(r[0] for r in runs) / len(runs), sum(r[1] for r in runs) / len(runs)))
        ax.plot([p[0] / 1000 for p in pts], [p[1] for p in pts], marker="o", label=algo)
    ax.set_xlabel("Throughput (kops/sec)")
    ax.set_ylabel(f"Latency {lat_key} (ms)")
    ax.set_title(MODE_NAMES.get(mode, f"mode {mode}"))
    ax.grid(True, alpha=0.3)
    ax.legend()
    out = os.path.join(os.path.dirname(csv_path), f"latency_throughput_mode{mode}_{lat_key}.png")
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    print(f"Saved {out}")

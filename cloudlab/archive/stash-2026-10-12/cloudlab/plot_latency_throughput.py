#!/usr/bin/env python3
"""Plot latency x throughput curves from cloudlab/results/latency_throughput.csv.

One figure per mode (0 = PQC on view change, 1 = zero trust), one line per algorithm.
Repeated runs with the same (mode, algorithm, clients) are averaged.

Usage: python3 cloudlab/plot_latency_throughput.py [csv] [--lat avg|p50|p90|p99]
"""
import argparse
import csv
import os
import sys
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
parser = argparse.ArgumentParser(description="Plot latency x throughput curves.")
parser.add_argument("csv", nargs="?", default=os.path.join(HERE, "results", "latency_throughput.csv"), help="CSV file path")
parser.add_argument("--lat", default="avg", choices=["avg", "p50", "p90", "p99"], help="Latency percentile")
parsed_args = parser.parse_args()

csv_path = parsed_args.csv
lat_key = parsed_args.lat

MODE_NAMES = {
    "0": "Mode 0: PQC on View Change (Hybrid/MACs)",
    "1": "Mode 1: Zero-Trust Post-Quantum (All Requests Signed)",
    "2": "Mode 2: Server Verification Benchmark (Nosig Clients)"
}

ALGO_COLORS = {
    "RSA": "#4A90E2",
    "ECDSA": "#50E3C2",
    "Falcon-512": "#F5A623",
    "Falcon-1024": "#D0021B",
    "ML-DSA-44": "#7ED321",
    "ML-DSA-65": "#9013FE",
    "ML-DSA-87": "#417505"
}

ALGO_MARKERS = {
    "RSA": "o",
    "ECDSA": "s",
    "Falcon-512": "^",
    "Falcon-1024": "v",
    "ML-DSA-44": "D",
    "ML-DSA-65": "P",
    "ML-DSA-87": "X"
}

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
        color = ALGO_COLORS.get(algo, "gray")
        marker = ALGO_MARKERS.get(algo, "o")
        ax.plot([p[0] / 1000 for p in pts], [p[1] for p in pts], marker=marker, color=color, label=algo)
    ax.set_xlabel("Throughput (kops/sec)")
    ax.set_ylabel(f"Latency {lat_key} (ms)")
    ax.set_title(MODE_NAMES.get(mode, f"mode {mode}"))
    ax.grid(True, alpha=0.3)
    ax.legend()
    out = os.path.join(os.path.dirname(csv_path), f"latency_throughput_mode{mode}_{lat_key}.png")
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    print(f"Saved {out}")

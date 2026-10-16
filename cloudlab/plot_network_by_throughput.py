#!/usr/bin/env python3
"""Generate publication-ready plots for Network Usage vs Throughput.

Generates:
1. network_vs_throughput_curves.png / .pdf (Bandwidth MB/s vs Throughput kops/s curves)
2. network_bytes_per_op_comparison.png / .pdf (Bytes transmitted per operation - Network Efficiency)
3. network_bandwidth_vs_throughput_zero_trust.png / .pdf (Dedicated Mode 1 trade-off curve)
"""
import os
import sys
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# Styling for academic papers
plt.rcParams.update({
    "font.size": 11,
    "axes.labelsize": 12,
    "axes.titlesize": 13,
    "xtick.labelsize": 10,
    "ytick.labelsize": 10,
    "legend.fontsize": 9.5,
    "figure.titlesize": 14,
    "lines.linewidth": 2.0,
    "lines.markersize": 6,
    "grid.alpha": 0.35,
    "grid.linestyle": "--"
})

HERE = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(HERE, "results", "latency_throughput.csv")
OUT_DIR = os.path.join(HERE, "results", "plots")
os.makedirs(OUT_DIR, exist_ok=True)

df = pd.read_csv(CSV_PATH)

num_cols = ["clients", "client_ops_sec", "leader_tx_MBps", "leader_rx_MBps",
            "replicas_tx_avg_MBps", "replicas_rx_avg_MBps"]
for col in num_cols:
    df[col] = pd.to_numeric(df[col], errors="coerce")

df = df.dropna(subset=["client_ops_sec", "leader_tx_MBps"])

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

ALGOS = ["RSA", "ECDSA", "Falcon-512", "Falcon-1024", "ML-DSA-44", "ML-DSA-65", "ML-DSA-87"]

# -------------------------------------------------------------
# 1. Network Bandwidth (MB/s) vs Throughput (kops/s) - Mode 1 (Zero-Trust)
# -------------------------------------------------------------
fig, ax = plt.subplots(figsize=(8.5, 5.2))
df_m1 = df[df["mode"] == 1]

for algo in ALGOS:
    sub = df_m1[df_m1["algorithm"] == algo].groupby("clients").mean(numeric_only=True).reset_index().sort_values("clients")
    if sub.empty:
        continue
    tput_kops = sub["client_ops_sec"] / 1000.0
    bw_mbps = sub["leader_tx_MBps"]
    color = ALGO_COLORS.get(algo, "gray")
    marker = ALGO_MARKERS.get(algo, "o")
    ax.plot(tput_kops, bw_mbps, label=algo, color=color, marker=marker, alpha=0.9)

ax.set_xlabel("Throughput (kops/sec)")
ax.set_ylabel("Leader Outgoing Bandwidth (MB/s)")
ax.set_title("Mode 1 (Zero-Trust): Network Bandwidth vs. Achieved Throughput", fontweight="bold")
ax.grid(True)
ax.legend(frameon=True, loc="center right")

fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "network_bandwidth_vs_throughput_zero_trust.png"), dpi=300)
fig.savefig(os.path.join(OUT_DIR, "network_bandwidth_vs_throughput_zero_trust.pdf"))
plt.close(fig)
print("Generated network_bandwidth_vs_throughput_zero_trust")

# -------------------------------------------------------------
# 2. Side-by-Side: Network vs Throughput (Mode 1 Zero-Trust vs Mode 0/2 MACs)
# -------------------------------------------------------------
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.2))

# Subplot 1: Mode 1 (Zero-Trust)
for algo in ALGOS:
    sub = df_m1[df_m1["algorithm"] == algo].groupby("clients").mean(numeric_only=True).reset_index().sort_values("clients")
    if sub.empty:
        continue
    ax1.plot(sub["client_ops_sec"] / 1000.0, sub["leader_tx_MBps"],
             label=algo, color=ALGO_COLORS.get(algo, "gray"),
             marker=ALGO_MARKERS.get(algo, "o"), alpha=0.9)

ax1.set_xlabel("Throughput (kops/sec)")
ax1.set_ylabel("Leader Outgoing Bandwidth (MB/s)")
ax1.set_title("(a) Mode 1: Zero-Trust (Client Signed)", fontweight="bold")
ax1.grid(True)
ax1.legend(frameon=True, loc="center right")

# Subplot 2: Mode 0 (View-Change Only / MACs)
df_m0 = df[df["mode"] == 0]
for algo in ALGOS:
    sub = df_m0[df_m0["algorithm"] == algo].groupby("clients").mean(numeric_only=True).reset_index().sort_values("clients")
    if sub.empty:
        continue
    ax2.plot(sub["client_ops_sec"] / 1000.0, sub["leader_tx_MBps"],
             label=algo, color=ALGO_COLORS.get(algo, "gray"),
             marker=ALGO_MARKERS.get(algo, "o"), alpha=0.9)

ax2.set_xlabel("Throughput (kops/sec)")
ax2.set_ylabel("Leader Outgoing Bandwidth (MB/s)")
ax2.set_title("(b) Mode 0: Post-Quantum View-Change (MACs)", fontweight="bold")
ax2.grid(True)
ax2.legend(frameon=True, loc="upper left")

fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "network_vs_throughput_curves.png"), dpi=300)
fig.savefig(os.path.join(OUT_DIR, "network_vs_throughput_curves.pdf"))
plt.close(fig)
print("Generated network_vs_throughput_curves")

# -------------------------------------------------------------
# 3. Network Cost per Operation: Bytes Transmitted per Operation (Leader TX)
# -------------------------------------------------------------
fig, ax = plt.subplots(figsize=(10.5, 5.5))
c1600 = df[df["clients"] == 1600]

bytes_per_op_m1 = []
bytes_per_op_m0 = []
present_algos = []

for a in ALGOS:
    r1 = c1600[(c1600["mode"] == 1) & (c1600["algorithm"] == a)]
    r0 = c1600[(c1600["mode"] == 0) & (c1600["algorithm"] == a)]
    if not r1.empty and not r0.empty:
        present_algos.append(a)
        # Bytes per op = (Leader TX MB/s * 1024 * 1024) / (Throughput ops/sec)
        b_m1 = (r1["leader_tx_MBps"].mean() * 1024.0 * 1024.0) / r1["client_ops_sec"].mean()
        b_m0 = (r0["leader_tx_MBps"].mean() * 1024.0 * 1024.0) / r0["client_ops_sec"].mean()
        bytes_per_op_m1.append(b_m1)
        bytes_per_op_m0.append(b_m0)

x = np.arange(len(present_algos))
width = 0.38

rects1 = ax.bar(x - width/2, [b / 1024.0 for b in bytes_per_op_m0], width,
                label="Mode 0: PQC View-Change (MACs)", color="#4A90E2", edgecolor="black", alpha=0.85)
rects2 = ax.bar(x + width/2, [b / 1024.0 for b in bytes_per_op_m1], width,
                label="Mode 1: Zero-Trust (Client Signed)", color="#E94E77", edgecolor="black", alpha=0.85)

ax.set_ylabel("Network Payload per Operation (KB / op)")
ax.set_title("Network Cost per Throughput: Leader Transmission per Operation (1600 Clients)", fontweight="bold")
ax.set_xticks(x)
ax.set_xticklabels(present_algos, rotation=15, ha="right")
ax.legend(frameon=True, loc="upper left")
ax.grid(axis="y")

for rect in rects1:
    h = rect.get_height()
    ax.annotate(f"{h:.2f} KB", xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=8)

for rect in rects2:
    h = rect.get_height()
    ax.annotate(f"{h:.1f} KB", xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=8, fontweight="bold")

fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "network_bytes_per_op_comparison.png"), dpi=300)
fig.savefig(os.path.join(OUT_DIR, "network_bytes_per_op_comparison.pdf"))
plt.close(fig)
print("Generated network_bytes_per_op_comparison")

print("All network vs throughput figures successfully generated!")

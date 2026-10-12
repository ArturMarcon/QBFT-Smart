#!/usr/bin/env python3
"""Generate publication-ready plots from cloudlab/results/latency_throughput.csv.

Generates:
1. latency_throughput_mode0.png / .pdf (Mode 0: PQC on View Change)
2. latency_throughput_mode1.png / .pdf (Mode 1: Zero-Trust)
3. max_throughput_comparison.png / .pdf (Bar chart: Peak throughput Mode 0 vs Mode 1)
4. network_bandwidth_comparison.png / .pdf (Network TX/RX bandwidth across algorithms)
5. cpu_utilization_comparison.png / .pdf (Replica CPU vs Client CPU)
6. latency_tail_p99_comparison.png / .pdf (Tail Latency p99)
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
    "legend.fontsize": 10,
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

# Clean numeric columns
num_cols = ["clients", "server_avg_ops_sec", "server_peak_ops_sec", "client_ops_sec",
            "lat_avg_ms", "lat_p50_ms", "lat_p90_ms", "lat_p99_ms",
            "leader_cpu_pct", "replicas_cpu_avg_pct", "clients_cpu_avg_pct",
            "leader_tx_MBps", "leader_rx_MBps"]
for col in num_cols:
    df[col] = pd.to_numeric(df[col], errors="coerce")

df = df.dropna(subset=["client_ops_sec", "lat_avg_ms"])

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
# 1. Latency x Throughput Curves (Mode 0 & Mode 1)
# -------------------------------------------------------------
for mode, title, suffix in [
    (0, "Scenario A: Post-Quantum View-Change (Hybrid/MACs)", "mode0"),
    (1, "Scenario B: Zero-Trust Post-Quantum (All Requests Signed)", "mode1")
]:
    df_mode = df[df["mode"] == mode]
    fig, ax = plt.subplots(figsize=(8, 5))
    
    for algo in ALGOS:
        sub = df_mode[df_mode["algorithm"] == algo].sort_values("clients")
        if sub.empty:
            continue
        tput_kops = sub["client_ops_sec"] / 1000.0
        lat_ms = sub["lat_avg_ms"]
        color = ALGO_COLORS.get(algo, "gray")
        marker = ALGO_MARKERS.get(algo, "o")
        ax.plot(tput_kops, lat_ms, label=algo, color=color, marker=marker, alpha=0.9)

    ax.set_xlabel("Throughput (kops/sec)")
    ax.set_ylabel("Average Latency (ms)")
    ax.set_title(title, fontweight="bold")
    ax.grid(True)
    ax.legend(frameon=True, loc="upper left" if mode == 1 else "upper left")
    
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, f"latency_throughput_{suffix}.png"), dpi=300)
    fig.savefig(os.path.join(OUT_DIR, f"latency_throughput_{suffix}.pdf"))
    plt.close(fig)
    print(f"Generated latency_throughput_{suffix}")

# -------------------------------------------------------------
# 2. Maximum Throughput Bar Chart (Mode 0 vs Mode 1 at 1600 clients)
# -------------------------------------------------------------
fig, ax = plt.subplots(figsize=(9, 5))
c1600 = df[df["clients"] == 1600]

m0_vals = []
m1_vals = []
present_algos = []

for a in ALGOS:
    row0 = c1600[(c1600["mode"] == 0) & (c1600["algorithm"] == a)]
    row1 = c1600[(c1600["mode"] == 1) & (c1600["algorithm"] == a)]
    if not row0.empty and not row1.empty:
        present_algos.append(a)
        m0_vals.append(row0["client_ops_sec"].mean() / 1000.0)
        m1_vals.append(row1["client_ops_sec"].mean() / 1000.0)

x = np.arange(len(present_algos))
width = 0.38

rects1 = ax.bar(x - width/2, m0_vals, width, label="Mode 0: PQC View-Change (Hybrid)", color="#4A90E2", edgecolor="black", alpha=0.85)
rects2 = ax.bar(x + width/2, m1_vals, width, label="Mode 1: Zero-Trust PQC", color="#E94E77", edgecolor="black", alpha=0.85)

ax.set_ylabel("Sustained Throughput (kops/sec)")
ax.set_title("Maximum Throughput Comparison (1600 Clients)", fontweight="bold")
ax.set_xticks(x)
ax.set_xticklabels(present_algos, rotation=15, ha="right")
ax.legend(frameon=True)
ax.grid(axis="y")

# Add value labels on top of bars
def autolabel(rects):
    for rect in rects:
        height = rect.get_height()
        ax.annotate(f"{height:.1f}k",
                    xy=(rect.get_x() + rect.get_width() / 2, height),
                    xytext=(0, 3), textcoords="offset points",
                    ha="center", va="bottom", fontsize=8.5)

autolabel(rects1)
autolabel(rects2)

fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "max_throughput_comparison.png"), dpi=300)
fig.savefig(os.path.join(OUT_DIR, "max_throughput_comparison.pdf"))
plt.close(fig)
print("Generated max_throughput_comparison")

# -------------------------------------------------------------
# 3. Network Bandwidth Utilization (Leader TX MB/s at 1600 clients)
# -------------------------------------------------------------
fig, ax = plt.subplots(figsize=(9, 5))
tx_vals_m0 = []
tx_vals_m1 = []

for a in present_algos:
    row0 = c1600[(c1600["mode"] == 0) & (c1600["algorithm"] == a)]
    row1 = c1600[(c1600["mode"] == 1) & (c1600["algorithm"] == a)]
    tx_vals_m0.append(row0["leader_tx_MBps"].mean() if not row0.empty else 0)
    tx_vals_m1.append(row1["leader_tx_MBps"].mean() if not row1.empty else 0)

rects1 = ax.bar(x - width/2, tx_vals_m0, width, label="Mode 0: PQC View-Change", color="#50E3C2", edgecolor="black", alpha=0.85)
rects2 = ax.bar(x + width/2, tx_vals_m1, width, label="Mode 1: Zero-Trust PQC", color="#F5A623", edgecolor="black", alpha=0.85)

ax.set_ylabel("Leader Outgoing Bandwidth (MB/s)")
ax.set_title("Leader Network Transmission Rate (1600 Clients)", fontweight="bold")
ax.set_xticks(x)
ax.set_xticklabels(present_algos, rotation=15, ha="right")
ax.legend(frameon=True)
ax.grid(axis="y")

for rect in rects1:
    h = rect.get_height()
    ax.annotate(f"{h:.1f}", xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=8.5)
for rect in rects2:
    h = rect.get_height()
    ax.annotate(f"{h:.1f}", xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=8.5)

fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "network_bandwidth_comparison.png"), dpi=300)
fig.savefig(os.path.join(OUT_DIR, "network_bandwidth_comparison.pdf"))
plt.close(fig)
print("Generated network_bandwidth_comparison")

# -------------------------------------------------------------
# 4. Tail Latency (p99 vs p50) in Mode 1
# -------------------------------------------------------------
fig, ax = plt.subplots(figsize=(9, 5))
p50_vals = []
p99_vals = []

for a in present_algos:
    row1 = c1600[(c1600["mode"] == 1) & (c1600["algorithm"] == a)]
    p50_vals.append(row1["lat_p50_ms"].mean() if not row1.empty else 0)
    p99_vals.append(row1["lat_p99_ms"].mean() if not row1.empty else 0)

rects1 = ax.bar(x - width/2, p50_vals, width, label="Median Latency (p50)", color="#7ED321", edgecolor="black", alpha=0.85)
rects2 = ax.bar(x + width/2, p99_vals, width, label="Tail Latency (p99)", color="#D0021B", edgecolor="black", alpha=0.85)

ax.set_ylabel("Latency (ms)")
ax.set_title("Zero-Trust Mode: Median vs Tail Latency (1600 Clients)", fontweight="bold")
ax.set_xticks(x)
ax.set_xticklabels(present_algos, rotation=15, ha="right")
ax.legend(frameon=True)
ax.grid(axis="y")

for rect in rects1:
    h = rect.get_height()
    ax.annotate(f"{int(h)}ms", xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=8)
for rect in rects2:
    h = rect.get_height()
    ax.annotate(f"{int(h)}ms", xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=8)

fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "tail_latency_comparison.png"), dpi=300)
fig.savefig(os.path.join(OUT_DIR, "tail_latency_comparison.pdf"))
plt.close(fig)
print("Generated tail_latency_comparison")

# -------------------------------------------------------------
# 5. CPU Utilization in Zero-Trust Mode (Leader vs Replicas vs Clients)
# -------------------------------------------------------------
fig, ax = plt.subplots(figsize=(9.5, 5.2))
leader_cpu_vals = []
replicas_cpu_vals = []
clients_cpu_vals = []

for a in present_algos:
    row1 = c1600[(c1600["mode"] == 1) & (c1600["algorithm"] == a)]
    leader_cpu_vals.append(row1["leader_cpu_pct"].mean() if not row1.empty else 0)
    replicas_cpu_vals.append(row1["replicas_cpu_avg_pct"].mean() if not row1.empty else 0)
    clients_cpu_vals.append(row1["clients_cpu_avg_pct"].mean() if not row1.empty else 0)

w3 = 0.26
rects_lead = ax.bar(x - w3, leader_cpu_vals, w3, label="Leader CPU (%)", color="#D0021B", edgecolor="black", alpha=0.85)
rects_rep  = ax.bar(x, replicas_cpu_vals, w3, label="Replicas Avg CPU (%)", color="#F5A623", edgecolor="black", alpha=0.85)
rects_cli  = ax.bar(x + w3, clients_cpu_vals, w3, label="Clients Avg CPU (%)", color="#4A90E2", edgecolor="black", alpha=0.85)

ax.set_ylabel("CPU Utilization (%) [Whole Server / 40 Cores]")
ax.set_title("Zero-Trust Mode: CPU Utilization (1600 Clients)", fontweight="bold")
ax.set_xticks(x)
ax.set_xticklabels(present_algos, rotation=15, ha="right")
ax.set_ylim(0, max(max(leader_cpu_vals), max(replicas_cpu_vals), max(clients_cpu_vals)) * 1.25)
ax.legend(frameon=True, loc="upper right")
ax.grid(axis="y")

for rect in rects_lead:
    h = rect.get_height()
    ax.annotate(f"{h:.1f}%", xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=8)
for rect in rects_rep:
    h = rect.get_height()
    ax.annotate(f"{h:.1f}%", xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=8)
for rect in rects_cli:
    h = rect.get_height()
    ax.annotate(f"{h:.1f}%", xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=8)

fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "cpu_usage_zero_trust.png"), dpi=300)
fig.savefig(os.path.join(OUT_DIR, "cpu_usage_zero_trust.pdf"))
plt.close(fig)
print("Generated cpu_usage_zero_trust")

# -------------------------------------------------------------
# 6. Leader CPU scaling vs Client count in Zero-Trust Mode
# -------------------------------------------------------------
fig, ax = plt.subplots(figsize=(8.5, 5))
df_m1 = df[df["mode"] == 1]
for algo in ALGOS:
    sub = df_m1[df_m1["algorithm"] == algo].sort_values("clients")
    if sub.empty:
        continue
    color = ALGO_COLORS.get(algo, "gray")
    marker = ALGO_MARKERS.get(algo, "o")
    ax.plot(sub["clients"], sub["leader_cpu_pct"], label=algo, color=color, marker=marker, alpha=0.9)

ax.set_xlabel("Number of Clients")
ax.set_ylabel("Leader CPU Utilization (%) [40 Cores]")
ax.set_title("Zero-Trust Mode: Leader CPU Scaling vs Workload", fontweight="bold")
ax.grid(True)
ax.legend(frameon=True, loc="upper left")

fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "leader_cpu_scaling_zero_trust.png"), dpi=300)
fig.savefig(os.path.join(OUT_DIR, "leader_cpu_scaling_zero_trust.pdf"))
plt.close(fig)
print("Generated leader_cpu_scaling_zero_trust")

# -------------------------------------------------------------
# 7. CPU Cost per Throughput: CPU% per 1,000 ops/sec (True Cryptographic Cost)
# -------------------------------------------------------------
fig, ax = plt.subplots(figsize=(9.5, 5.2))
cpu_per_kops_vals = []

for a in present_algos:
    row1 = c1600[(c1600["mode"] == 1) & (c1600["algorithm"] == a)]
    if not row1.empty and row1["client_ops_sec"].mean() > 0:
        # (CPU % * 40 cores) / (throughput in kops) -> CPU-cores consumed per 1k ops/sec
        cost = (row1["leader_cpu_pct"].mean() / 100.0 * 40.0) / (row1["client_ops_sec"].mean() / 1000.0)
        cpu_per_kops_vals.append(cost)
    else:
        cpu_per_kops_vals.append(0)

bars = ax.bar(x, cpu_per_kops_vals, width=0.55,
              color=[ALGO_COLORS.get(a, "gray") for a in present_algos],
              edgecolor="black", alpha=0.85)

ax.set_ylabel("CPU Cost (Cores consumed per 1,000 ops/sec)")
ax.set_title("Zero-Trust Mode: Computational Cost per Throughput (1600 Clients)", fontweight="bold")
ax.set_xticks(x)
ax.set_xticklabels(present_algos, rotation=15, ha="right")
ax.grid(axis="y")

for rect in bars:
    h = rect.get_height()
    ax.annotate(f"{h:.2f} cores/kops",
                xy=(rect.get_x() + rect.get_width() / 2, h),
                xytext=(0, 3), textcoords="offset points",
                ha="center", va="bottom", fontsize=8.5, fontweight="bold")

fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "cpu_cost_per_throughput_zero_trust.png"), dpi=300)
fig.savefig(os.path.join(OUT_DIR, "cpu_cost_per_throughput_zero_trust.pdf"))
plt.close(fig)
print("Generated cpu_cost_per_throughput_zero_trust")

# -------------------------------------------------------------
# 8. CPU Utilization vs Throughput Curve (Trade-off Curve)
# -------------------------------------------------------------
fig, ax = plt.subplots(figsize=(8.5, 5.2))
for algo in ALGOS:
    sub = df_m1[df_m1["algorithm"] == algo].sort_values("clients")
    if sub.empty:
        continue
    color = ALGO_COLORS.get(algo, "gray")
    marker = ALGO_MARKERS.get(algo, "o")
    ax.plot(sub["client_ops_sec"] / 1000.0, sub["leader_cpu_pct"],
            label=algo, color=color, marker=marker, alpha=0.9)

ax.set_xlabel("Throughput (kops/sec)")
ax.set_ylabel("Leader CPU Utilization (%) [40 Cores]")
ax.set_title("Zero-Trust Mode: CPU Utilization vs Achieved Throughput", fontweight="bold")
ax.grid(True)
ax.legend(frameon=True, loc="lower right")

fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "cpu_vs_throughput_curve_zero_trust.png"), dpi=300)
fig.savefig(os.path.join(OUT_DIR, "cpu_vs_throughput_curve_zero_trust.pdf"))
plt.close(fig)
print("Generated cpu_vs_throughput_curve_zero_trust")

print("All publication-ready plots generated in cloudlab/results/plots/")



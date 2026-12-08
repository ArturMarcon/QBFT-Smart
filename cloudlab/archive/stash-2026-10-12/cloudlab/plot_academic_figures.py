#!/usr/bin/env python3
"""Generate publication-ready plots from cloudlab/results/latency_throughput.csv.

Covers all 3 evaluated modes:
  Mode 0: PQC on View Change (Hybrid/MACs on normal path)
  Mode 1: Zero-Trust Post-Quantum (All Client Requests Signed)
  Mode 2: Server-Side Verification Benchmark (Nosig Clients, Replica Local Verification)

Generates:
1. Latency x Throughput Curves per mode (mode0, mode1, mode2)
2. 3-Panel Side-by-Side Latency x Throughput Comparison (1x3 subplots)
3. Maximum Sustained Throughput Comparison (Mode 0 vs Mode 1 vs Mode 2)
4. Average & Tail Latency (p99) Comparison across all 3 Modes
5. Leader CPU Utilization Comparison across all 3 Modes (1600 Clients)
6. Leader Network Bandwidth Comparison across all 3 Modes
7. CPU vs Workload Scaling across Client Counts
8. Computational Cost per Throughput (Cores consumed per 1,000 ops/sec)
9. CPU Utilization vs Throughput Trade-off Curves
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
# 1. Latency x Throughput Curves per Mode (Mode 0, Mode 1, Mode 2)
# -------------------------------------------------------------
modes_meta = [
    (0, "Mode 0: Post-Quantum View-Change (Hybrid/MACs)", "mode0"),
    (1, "Mode 1: Zero-Trust Post-Quantum (All Requests Signed)", "mode1"),
    (2, "Mode 2: Server Verification Benchmark (Nosig Clients)", "mode2")
]

for mode, title, suffix in modes_meta:
    df_mode = df[df["mode"] == mode]
    fig, ax = plt.subplots(figsize=(8, 5))
    
    for algo in ALGOS:
        sub = df_mode[df_mode["algorithm"] == algo].groupby("clients").mean(numeric_only=True).reset_index().sort_values("clients")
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
    ax.legend(frameon=True, loc="upper left")
    
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, f"latency_throughput_{suffix}.png"), dpi=300)
    fig.savefig(os.path.join(OUT_DIR, f"latency_throughput_{suffix}.pdf"))
    plt.close(fig)
    print(f"Generated latency_throughput_{suffix}")

# -------------------------------------------------------------
# 2. Latency x Throughput 3-Panel Side-by-Side Comparison
# -------------------------------------------------------------
fig, axes = plt.subplots(1, 3, figsize=(18, 5.2), sharey=False)
for idx, (mode, title, _) in enumerate(modes_meta):
    ax = axes[idx]
    df_mode = df[df["mode"] == mode]
    for algo in ALGOS:
        sub = df_mode[df_mode["algorithm"] == algo].groupby("clients").mean(numeric_only=True).reset_index().sort_values("clients")
        if sub.empty:
            continue
        tput_kops = sub["client_ops_sec"] / 1000.0
        lat_ms = sub["lat_avg_ms"]
        color = ALGO_COLORS.get(algo, "gray")
        marker = ALGO_MARKERS.get(algo, "o")
        ax.plot(tput_kops, lat_ms, label=algo, color=color, marker=marker, alpha=0.9)
    ax.set_xlabel("Throughput (kops/sec)")
    ax.set_ylabel("Average Latency (ms)" if idx == 0 else "")
    ax.set_title(title.split(":")[0] + "\n" + title.split(":")[1].strip(), fontweight="bold", fontsize=11)
    ax.grid(True)
    if idx == 0:
        ax.legend(frameon=True, loc="upper left", fontsize=8.5)

fig.suptitle("Throughput vs. Latency Across Consensus Modes", fontweight="bold", fontsize=14, y=1.02)
fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "latency_throughput_3modes_panel.png"), dpi=300, bbox_inches="tight")
fig.savefig(os.path.join(OUT_DIR, "latency_throughput_3modes_panel.pdf"), bbox_inches="tight")
plt.close(fig)
print("Generated latency_throughput_3modes_panel")

# -------------------------------------------------------------
# 3. Maximum Throughput Bar Chart (Mode 0 vs Mode 1 vs Mode 2 at 1600 clients)
# -------------------------------------------------------------
fig, ax = plt.subplots(figsize=(10.5, 5.5))
c1600 = df[df["clients"] == 1600]

m0_vals = []
m1_vals = []
m2_vals = []
present_algos = []

for a in ALGOS:
    row0 = c1600[(c1600["mode"] == 0) & (c1600["algorithm"] == a)]
    row1 = c1600[(c1600["mode"] == 1) & (c1600["algorithm"] == a)]
    row2 = c1600[(c1600["mode"] == 2) & (c1600["algorithm"] == a)]
    if not row0.empty and not row1.empty and not row2.empty:
        present_algos.append(a)
        m0_vals.append(row0["client_ops_sec"].mean() / 1000.0)
        m1_vals.append(row1["client_ops_sec"].mean() / 1000.0)
        m2_vals.append(row2["client_ops_sec"].mean() / 1000.0)

x = np.arange(len(present_algos))
width = 0.27

rects1 = ax.bar(x - width, m0_vals, width, label="Mode 0: PQC View-Change (Hybrid/MACs)", color="#4A90E2", edgecolor="black", alpha=0.88)
rects2 = ax.bar(x,         m1_vals, width, label="Mode 1: Zero-Trust PQC (Signed Requests)", color="#E94E77", edgecolor="black", alpha=0.88)
rects3 = ax.bar(x + width, m2_vals, width, label="Mode 2: Server Verification Benchmark", color="#50E3C2", edgecolor="black", alpha=0.88)

ax.set_ylabel("Sustained Throughput (kops/sec)")
ax.set_title("Maximum Sustained Throughput Comparison (1600 Clients)", fontweight="bold")
ax.set_xticks(x)
ax.set_xticklabels(present_algos, rotation=15, ha="right")
ax.legend(frameon=True, loc="upper right")
ax.grid(axis="y")

def autolabel_bars(rects, fmt="{:.1f}k"):
    for rect in rects:
        height = rect.get_height()
        ax.annotate(fmt.format(height),
                    xy=(rect.get_x() + rect.get_width() / 2, height),
                    xytext=(0, 3), textcoords="offset points",
                    ha="center", va="bottom", fontsize=8)

autolabel_bars(rects1)
autolabel_bars(rects2)
autolabel_bars(rects3)

fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "max_throughput_comparison.png"), dpi=300)
fig.savefig(os.path.join(OUT_DIR, "max_throughput_comparison.pdf"))
fig.savefig(os.path.join(OUT_DIR, "max_throughput_comparison_3modes.png"), dpi=300)
fig.savefig(os.path.join(OUT_DIR, "max_throughput_comparison_3modes.pdf"))
plt.close(fig)
print("Generated max_throughput_comparison")

# -------------------------------------------------------------
# 4. Latency Comparison across 3 Modes (Average Latency at 1600 clients)
# -------------------------------------------------------------
fig, ax = plt.subplots(figsize=(10.5, 5.5))
lat_m0 = [c1600[(c1600["mode"] == 0) & (c1600["algorithm"] == a)]["lat_avg_ms"].mean() for a in present_algos]
lat_m1 = [c1600[(c1600["mode"] == 1) & (c1600["algorithm"] == a)]["lat_avg_ms"].mean() for a in present_algos]
lat_m2 = [c1600[(c1600["mode"] == 2) & (c1600["algorithm"] == a)]["lat_avg_ms"].mean() for a in present_algos]

rects_l0 = ax.bar(x - width, lat_m0, width, label="Mode 0: PQC View-Change", color="#4A90E2", edgecolor="black", alpha=0.88)
rects_l1 = ax.bar(x,         lat_m1, width, label="Mode 1: Zero-Trust PQC", color="#E94E77", edgecolor="black", alpha=0.88)
rects_l2 = ax.bar(x + width, lat_m2, width, label="Mode 2: Server Verification Benchmark", color="#50E3C2", edgecolor="black", alpha=0.88)

ax.set_ylabel("Average Latency (ms) [Log Scale]")
ax.set_yscale("log")
ax.set_title("Average Latency Comparison across Modes (1600 Clients, Log Scale)", fontweight="bold")
ax.set_xticks(x)
ax.set_xticklabels(present_algos, rotation=15, ha="right")
ax.legend(frameon=True, loc="upper left")
ax.grid(axis="y", which="both")

for rect in rects_l0 + rects_l1 + rects_l2:
    h = rect.get_height()
    ax.annotate(f"{int(round(h))}ms" if h >= 10 else f"{h:.1f}ms",
                xy=(rect.get_x() + rect.get_width() / 2, h),
                xytext=(0, 2), textcoords="offset points",
                ha="center", va="bottom", fontsize=7.5)

fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "latency_comparison_3modes.png"), dpi=300)
fig.savefig(os.path.join(OUT_DIR, "latency_comparison_3modes.pdf"))
plt.close(fig)
print("Generated latency_comparison_3modes")

# -------------------------------------------------------------
# 5. Network Bandwidth Utilization (Leader TX MB/s at 1600 clients)
# -------------------------------------------------------------
fig, ax = plt.subplots(figsize=(10.5, 5.5))
tx_vals_m0 = [c1600[(c1600["mode"] == 0) & (c1600["algorithm"] == a)]["leader_tx_MBps"].mean() for a in present_algos]
tx_vals_m1 = [c1600[(c1600["mode"] == 1) & (c1600["algorithm"] == a)]["leader_tx_MBps"].mean() for a in present_algos]
tx_vals_m2 = [c1600[(c1600["mode"] == 2) & (c1600["algorithm"] == a)]["leader_tx_MBps"].mean() for a in present_algos]

rects_tx0 = ax.bar(x - width, tx_vals_m0, width, label="Mode 0: PQC View-Change", color="#4A90E2", edgecolor="black", alpha=0.88)
rects_tx1 = ax.bar(x,         tx_vals_m1, width, label="Mode 1: Zero-Trust PQC", color="#E94E77", edgecolor="black", alpha=0.88)
rects_tx2 = ax.bar(x + width, tx_vals_m2, width, label="Mode 2: Server Verification Benchmark", color="#50E3C2", edgecolor="black", alpha=0.88)

ax.set_ylabel("Leader Outgoing Bandwidth (MB/s)")
ax.set_title("Leader Network Transmission Rate (1600 Clients)", fontweight="bold")
ax.set_xticks(x)
ax.set_xticklabels(present_algos, rotation=15, ha="right")
ax.legend(frameon=True)
ax.grid(axis="y")

for rect in rects_tx0 + rects_tx1 + rects_tx2:
    h = rect.get_height()
    ax.annotate(f"{h:.1f}", xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=7.5)

fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "network_bandwidth_comparison.png"), dpi=300)
fig.savefig(os.path.join(OUT_DIR, "network_bandwidth_comparison.pdf"))
fig.savefig(os.path.join(OUT_DIR, "network_bandwidth_comparison_3modes.png"), dpi=300)
fig.savefig(os.path.join(OUT_DIR, "network_bandwidth_comparison_3modes.pdf"))
plt.close(fig)
print("Generated network_bandwidth_comparison")

# -------------------------------------------------------------
# 6. Leader CPU Utilization Comparison across 3 Modes (1600 Clients)
# -------------------------------------------------------------
fig, ax = plt.subplots(figsize=(10.5, 5.5))
cpu_lead_m0 = [c1600[(c1600["mode"] == 0) & (c1600["algorithm"] == a)]["leader_cpu_pct"].mean() for a in present_algos]
cpu_lead_m1 = [c1600[(c1600["mode"] == 1) & (c1600["algorithm"] == a)]["leader_cpu_pct"].mean() for a in present_algos]
cpu_lead_m2 = [c1600[(c1600["mode"] == 2) & (c1600["algorithm"] == a)]["leader_cpu_pct"].mean() for a in present_algos]

rects_c0 = ax.bar(x - width, cpu_lead_m0, width, label="Mode 0: PQC View-Change", color="#4A90E2", edgecolor="black", alpha=0.88)
rects_c1 = ax.bar(x,         cpu_lead_m1, width, label="Mode 1: Zero-Trust PQC", color="#E94E77", edgecolor="black", alpha=0.88)
rects_c2 = ax.bar(x + width, cpu_lead_m2, width, label="Mode 2: Server Verification Benchmark", color="#50E3C2", edgecolor="black", alpha=0.88)

ax.set_ylabel("Leader CPU Utilization (%) [40 Cores]")
ax.set_title("Leader Server CPU Utilization Comparison (1600 Clients)", fontweight="bold")
ax.set_xticks(x)
ax.set_xticklabels(present_algos, rotation=15, ha="right")
ax.legend(frameon=True, loc="upper left")
ax.grid(axis="y")

for rect in rects_c0 + rects_c1 + rects_c2:
    h = rect.get_height()
    ax.annotate(f"{h:.1f}%", xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=7.5)

fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "cpu_usage_comparison_3modes.png"), dpi=300)
fig.savefig(os.path.join(OUT_DIR, "cpu_usage_comparison_3modes.pdf"))
plt.close(fig)
print("Generated cpu_usage_comparison_3modes")

# -------------------------------------------------------------
# 7. Tail Latency (p99 vs p50) in Mode 1
# -------------------------------------------------------------
fig, ax = plt.subplots(figsize=(9, 5))
p50_vals = [c1600[(c1600["mode"] == 1) & (c1600["algorithm"] == a)]["lat_p50_ms"].mean() for a in present_algos]
p99_vals = [c1600[(c1600["mode"] == 1) & (c1600["algorithm"] == a)]["lat_p99_ms"].mean() for a in present_algos]

w2 = 0.38
rects_p50 = ax.bar(x - w2/2, p50_vals, w2, label="Median Latency (p50)", color="#7ED321", edgecolor="black", alpha=0.85)
rects_p99 = ax.bar(x + w2/2, p99_vals, w2, label="Tail Latency (p99)", color="#D0021B", edgecolor="black", alpha=0.85)

ax.set_ylabel("Latency (ms)")
ax.set_title("Zero-Trust Mode: Median vs Tail Latency (1600 Clients)", fontweight="bold")
ax.set_xticks(x)
ax.set_xticklabels(present_algos, rotation=15, ha="right")
ax.legend(frameon=True)
ax.grid(axis="y")

for rect in rects_p50 + rects_p99:
    h = rect.get_height()
    ax.annotate(f"{int(h)}ms", xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=8)

fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "tail_latency_comparison.png"), dpi=300)
fig.savefig(os.path.join(OUT_DIR, "tail_latency_comparison.pdf"))
plt.close(fig)
print("Generated tail_latency_comparison")

# -------------------------------------------------------------
# 8. CPU Utilization in Zero-Trust Mode (Leader vs Replicas vs Clients)
# -------------------------------------------------------------
fig, ax = plt.subplots(figsize=(9.5, 5.2))
leader_cpu_vals = [c1600[(c1600["mode"] == 1) & (c1600["algorithm"] == a)]["leader_cpu_pct"].mean() for a in present_algos]
replicas_cpu_vals = [c1600[(c1600["mode"] == 1) & (c1600["algorithm"] == a)]["replicas_cpu_avg_pct"].mean() for a in present_algos]
clients_cpu_vals = [c1600[(c1600["mode"] == 1) & (c1600["algorithm"] == a)]["clients_cpu_avg_pct"].mean() for a in present_algos]

w3 = 0.26
rects_lead = ax.bar(x - w3, leader_cpu_vals, w3, label="Leader CPU (%)", color="#D0021B", edgecolor="black", alpha=0.85)
rects_rep  = ax.bar(x, replicas_cpu_vals, w3, label="Replicas Avg CPU (%)", color="#F5A623", edgecolor="black", alpha=0.85)
rects_cli  = ax.bar(x + w3, clients_cpu_vals, w3, label="Clients Avg CPU (%)", color="#4A90E2", edgecolor="black", alpha=0.85)

ax.set_ylabel("CPU Utilization (%) [40 Cores]")
ax.set_title("Zero-Trust Mode: CPU Utilization (1600 Clients)", fontweight="bold")
ax.set_xticks(x)
ax.set_xticklabels(present_algos, rotation=15, ha="right")
ax.set_ylim(0, max(max(leader_cpu_vals), max(replicas_cpu_vals), max(clients_cpu_vals)) * 1.25)
ax.legend(frameon=True, loc="upper right")
ax.grid(axis="y")

for rect in rects_lead + rects_rep + rects_cli:
    h = rect.get_height()
    ax.annotate(f"{h:.1f}%", xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=7.5)

fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "cpu_usage_zero_trust.png"), dpi=300)
fig.savefig(os.path.join(OUT_DIR, "cpu_usage_zero_trust.pdf"))
plt.close(fig)
print("Generated cpu_usage_zero_trust")

# -------------------------------------------------------------
# 9. CPU Utilization in Mode 2 (Server Verification Benchmark)
# -------------------------------------------------------------
fig, ax = plt.subplots(figsize=(9.5, 5.2))
leader_cpu_m2 = [c1600[(c1600["mode"] == 2) & (c1600["algorithm"] == a)]["leader_cpu_pct"].mean() for a in present_algos]
replicas_cpu_m2 = [c1600[(c1600["mode"] == 2) & (c1600["algorithm"] == a)]["replicas_cpu_avg_pct"].mean() for a in present_algos]
clients_cpu_m2 = [c1600[(c1600["mode"] == 2) & (c1600["algorithm"] == a)]["clients_cpu_avg_pct"].mean() for a in present_algos]

rects_lead2 = ax.bar(x - w3, leader_cpu_m2, w3, label="Leader CPU (%)", color="#D0021B", edgecolor="black", alpha=0.85)
rects_rep2  = ax.bar(x, replicas_cpu_m2, w3, label="Replicas Avg CPU (%)", color="#F5A623", edgecolor="black", alpha=0.85)
rects_cli2  = ax.bar(x + w3, clients_cpu_m2, w3, label="Clients Avg CPU (%)", color="#4A90E2", edgecolor="black", alpha=0.85)

ax.set_ylabel("CPU Utilization (%) [40 Cores]")
ax.set_title("Mode 2 (Server Verification Benchmark): CPU Utilization (1600 Clients)", fontweight="bold")
ax.set_xticks(x)
ax.set_xticklabels(present_algos, rotation=15, ha="right")
ax.set_ylim(0, max(max(leader_cpu_m2), max(replicas_cpu_m2), max(clients_cpu_m2)) * 1.25)
ax.legend(frameon=True, loc="upper left")
ax.grid(axis="y")

for rect in rects_lead2 + rects_rep2 + rects_cli2:
    h = rect.get_height()
    ax.annotate(f"{h:.1f}%", xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=7.5)

fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "cpu_usage_mode2.png"), dpi=300)
fig.savefig(os.path.join(OUT_DIR, "cpu_usage_mode2.pdf"))
plt.close(fig)
print("Generated cpu_usage_mode2")

# -------------------------------------------------------------
# 10. Leader CPU scaling vs Client count (Mode 1 & Mode 2)
# -------------------------------------------------------------
for m, title, suffix in [(1, "Zero-Trust Mode: Leader CPU Scaling vs Workload", "zero_trust"),
                         (2, "Mode 2: Leader CPU Scaling vs Workload", "mode2")]:
    fig, ax = plt.subplots(figsize=(8.5, 5))
    df_m = df[df["mode"] == m]
    for algo in ALGOS:
        sub = df_m[df_m["algorithm"] == algo].groupby("clients").mean(numeric_only=True).reset_index().sort_values("clients")
        if sub.empty:
            continue
        color = ALGO_COLORS.get(algo, "gray")
        marker = ALGO_MARKERS.get(algo, "o")
        ax.plot(sub["clients"], sub["leader_cpu_pct"], label=algo, color=color, marker=marker, alpha=0.9)

    ax.set_xlabel("Number of Clients")
    ax.set_ylabel("Leader CPU Utilization (%) [40 Cores]")
    ax.set_title(title, fontweight="bold")
    ax.grid(True)
    ax.legend(frameon=True, loc="upper left")

    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, f"leader_cpu_scaling_{suffix}.png"), dpi=300)
    fig.savefig(os.path.join(OUT_DIR, f"leader_cpu_scaling_{suffix}.pdf"))
    plt.close(fig)
    print(f"Generated leader_cpu_scaling_{suffix}")

# -------------------------------------------------------------
# 11. CPU Cost per Throughput: Cores consumed per 1,000 ops/sec
# -------------------------------------------------------------
for m, title, suffix in [(1, "Zero-Trust Mode: Computational Cost per Throughput (1600 Clients)", "zero_trust"),
                         (2, "Mode 2: Computational Cost per Throughput (1600 Clients)", "mode2")]:
    fig, ax = plt.subplots(figsize=(9.5, 5.2))
    costs = []
    for a in present_algos:
        row = c1600[(c1600["mode"] == m) & (c1600["algorithm"] == a)]
        if not row.empty and row["client_ops_sec"].mean() > 0:
            cost = (row["leader_cpu_pct"].mean() / 100.0 * 40.0) / (row["client_ops_sec"].mean() / 1000.0)
            costs.append(cost)
        else:
            costs.append(0)

    bars = ax.bar(x, costs, width=0.55,
                  color=[ALGO_COLORS.get(a, "gray") for a in present_algos],
                  edgecolor="black", alpha=0.85)

    ax.set_ylabel("CPU Cost (Cores consumed per 1,000 ops/sec)")
    ax.set_title(title, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(present_algos, rotation=15, ha="right")
    ax.grid(axis="y")

    for rect in bars:
        h = rect.get_height()
        ax.annotate(f"{h:.2f}",
                    xy=(rect.get_x() + rect.get_width() / 2, h),
                    xytext=(0, 3), textcoords="offset points",
                    ha="center", va="bottom", fontsize=8.5, fontweight="bold")

    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, f"cpu_cost_per_throughput_{suffix}.png"), dpi=300)
    fig.savefig(os.path.join(OUT_DIR, f"cpu_cost_per_throughput_{suffix}.pdf"))
    plt.close(fig)
    print(f"Generated cpu_cost_per_throughput_{suffix}")

# -------------------------------------------------------------
# 12. CPU Utilization vs Throughput Trade-off Curve (Mode 1 & Mode 2)
# -------------------------------------------------------------
for m, title, suffix in [(1, "Zero-Trust Mode: CPU Utilization vs Achieved Throughput", "zero_trust"),
                         (2, "Mode 2: CPU Utilization vs Achieved Throughput", "mode2")]:
    fig, ax = plt.subplots(figsize=(8.5, 5.2))
    df_m = df[df["mode"] == m]
    for algo in ALGOS:
        sub = df_m[df_m["algorithm"] == algo].groupby("clients").mean(numeric_only=True).reset_index().sort_values("clients")
        if sub.empty:
            continue
        color = ALGO_COLORS.get(algo, "gray")
        marker = ALGO_MARKERS.get(algo, "o")
        ax.plot(sub["client_ops_sec"] / 1000.0, sub["leader_cpu_pct"],
                label=algo, color=color, marker=marker, alpha=0.9)

    ax.set_xlabel("Throughput (kops/sec)")
    ax.set_ylabel("Leader CPU Utilization (%) [40 Cores]")
    ax.set_title(title, fontweight="bold")
    ax.grid(True)
    ax.legend(frameon=True, loc="lower right" if m == 1 else "upper left")

    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, f"cpu_vs_throughput_curve_{suffix}.png"), dpi=300)
    fig.savefig(os.path.join(OUT_DIR, f"cpu_vs_throughput_curve_{suffix}.pdf"))
    plt.close(fig)
    print(f"Generated cpu_vs_throughput_curve_{suffix}")

# -------------------------------------------------------------
# 13. Network Bandwidth vs Throughput Curves (Mode 0, Mode 1, Mode 2)
# -------------------------------------------------------------
for m, title, suffix in [(0, "Mode 0 (PQC View-Change): Network TX vs Throughput", "mode0"),
                         (1, "Zero-Trust Mode: Network TX vs Throughput", "mode1"),
                         (2, "Mode 2: Network TX vs Throughput", "mode2")]:
    fig, ax = plt.subplots(figsize=(8.5, 5.2))
    df_m = df[df["mode"] == m]
    for algo in ALGOS:
        sub = df_m[df_m["algorithm"] == algo].groupby("clients").mean(numeric_only=True).reset_index().sort_values("clients")
        if sub.empty:
            continue
        color = ALGO_COLORS.get(algo, "gray")
        marker = ALGO_MARKERS.get(algo, "o")
        ax.plot(sub["client_ops_sec"] / 1000.0, sub["leader_tx_MBps"],
                label=algo, color=color, marker=marker, alpha=0.9)

    ax.set_xlabel("Throughput (kops/sec)")
    ax.set_ylabel("Leader Outgoing Bandwidth (MB/s)")
    ax.set_title(title, fontweight="bold")
    ax.grid(True)
    ax.legend(frameon=True, loc="upper left" if m != 1 else "upper left")

    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, f"network_vs_throughput_{suffix}.png"), dpi=300)
    fig.savefig(os.path.join(OUT_DIR, f"network_vs_throughput_{suffix}.pdf"))
    if m == 1:
        fig.savefig(os.path.join(OUT_DIR, "network_vs_throughput_zero_trust.png"), dpi=300)
        fig.savefig(os.path.join(OUT_DIR, "network_vs_throughput_zero_trust.pdf"))
    plt.close(fig)
    print(f"Generated network_vs_throughput_{suffix}")

# -------------------------------------------------------------
# 14. Network Bandwidth vs Throughput 3-Panel Side-by-Side Comparison
# -------------------------------------------------------------
fig, axes = plt.subplots(1, 3, figsize=(18, 5.2), sharey=False)
for idx, (mode, title, _) in enumerate(modes_meta):
    ax = axes[idx]
    df_mode = df[df["mode"] == mode]
    for algo in ALGOS:
        sub = df_mode[df_mode["algorithm"] == algo].groupby("clients").mean(numeric_only=True).reset_index().sort_values("clients")
        if sub.empty:
            continue
        tput_kops = sub["client_ops_sec"] / 1000.0
        tx_mbps = sub["leader_tx_MBps"]
        color = ALGO_COLORS.get(algo, "gray")
        marker = ALGO_MARKERS.get(algo, "o")
        ax.plot(tput_kops, tx_mbps, label=algo, color=color, marker=marker, alpha=0.9)
    ax.set_xlabel("Throughput (kops/sec)")
    ax.set_ylabel("Leader Outgoing Bandwidth (MB/s)" if idx == 0 else "")
    ax.set_title(title.split(":")[0] + "\n" + title.split(":")[1].strip(), fontweight="bold", fontsize=11)
    ax.grid(True)
    if idx == 0:
        ax.legend(frameon=True, loc="upper left", fontsize=8.5)

fig.suptitle("Throughput vs. Leader Network Outgoing Bandwidth Across Consensus Modes", fontweight="bold", fontsize=14, y=1.02)
fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "network_vs_throughput_3modes_panel.png"), dpi=300, bbox_inches="tight")
fig.savefig(os.path.join(OUT_DIR, "network_vs_throughput_3modes_panel.pdf"), bbox_inches="tight")
plt.close(fig)
print("Generated network_vs_throughput_3modes_panel")

# -------------------------------------------------------------
# 15. Network Cost per Operation: Bytes Transmitted per Operation (1600 Clients)
# -------------------------------------------------------------
fig, ax = plt.subplots(figsize=(10.5, 5.5))
bytes_m0 = []
bytes_m1 = []
bytes_m2 = []

for a in present_algos:
    row0 = c1600[(c1600["mode"] == 0) & (c1600["algorithm"] == a)]
    row1 = c1600[(c1600["mode"] == 1) & (c1600["algorithm"] == a)]
    row2 = c1600[(c1600["mode"] == 2) & (c1600["algorithm"] == a)]
    
    b0 = (row0["leader_tx_MBps"].mean() * 1e6) / row0["client_ops_sec"].mean() if not row0.empty and row0["client_ops_sec"].mean() > 0 else 0
    b1 = (row1["leader_tx_MBps"].mean() * 1e6) / row1["client_ops_sec"].mean() if not row1.empty and row1["client_ops_sec"].mean() > 0 else 0
    b2 = (row2["leader_tx_MBps"].mean() * 1e6) / row2["client_ops_sec"].mean() if not row2.empty and row2["client_ops_sec"].mean() > 0 else 0
    
    bytes_m0.append(b0)
    bytes_m1.append(b1)
    bytes_m2.append(b2)

rects_b0 = ax.bar(x - width, bytes_m0, width, label="Mode 0: PQC View-Change", color="#4A90E2", edgecolor="black", alpha=0.88)
rects_b1 = ax.bar(x,         bytes_m1, width, label="Mode 1: Zero-Trust PQC", color="#E94E77", edgecolor="black", alpha=0.88)
rects_b2 = ax.bar(x + width, bytes_m2, width, label="Mode 2: Server Verification Benchmark", color="#50E3C2", edgecolor="black", alpha=0.88)

ax.set_ylabel("Network Footprint (Bytes / Completed Operation) [Log Scale]")
ax.set_yscale("log")
ax.set_title("Network Cost per Completed Operation (1600 Clients, Log Scale)", fontweight="bold")
ax.set_xticks(x)
ax.set_xticklabels(present_algos, rotation=15, ha="right")
ax.legend(frameon=True, loc="upper left")
ax.grid(axis="y", which="both")

for rect in rects_b0 + rects_b1 + rects_b2:
    h = rect.get_height()
    label = f"{int(round(h))}B" if h < 1000 else f"{h/1000:.1f}KB"
    ax.annotate(label, xy=(rect.get_x() + rect.get_width()/2, h),
                xytext=(0, 2), textcoords="offset points",
                ha="center", va="bottom", fontsize=7.5)

fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "network_cost_per_op_3modes.png"), dpi=300)
fig.savefig(os.path.join(OUT_DIR, "network_cost_per_op_3modes.pdf"))
plt.close(fig)
print("Generated network_cost_per_op_3modes")

print("All academic publication plots successfully generated in cloudlab/results/plots/")

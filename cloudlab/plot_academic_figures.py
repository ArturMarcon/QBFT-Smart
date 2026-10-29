#!/usr/bin/env python3
"""Generate publication-ready plots from cloudlab/results/latency_throughput.csv.

Generates:
1. latency_throughput_mode0.png / .pdf (Mode 0: PQC on View Change / MACs)
2. latency_throughput_mode1.png / .pdf (Mode 1: Zero-Trust Live Client Signatures)
3. latency_throughput_mode2.png / .pdf (Mode 2: Replica Verification Benchmark / No Client Overhead)
4. max_throughput_comparison_3modes.png / .pdf (Bar chart: Peak throughput Mode 0 vs Mode 1 vs Mode 2)
5. network_bandwidth_comparison.png / .pdf (Leader network TX bandwidth across algorithms)
6. client_bottleneck_breakdown.png / .pdf (Client CPU & Throughput Collapse in Mode 1)
7. tail_latency_comparison.png / .pdf (Tail Latency p99)
8. cpu_cost_per_throughput_zero_trust.png / .pdf (Cores consumed per 1k ops/sec)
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
# 1. Latency x Throughput Curves (Mode 0, Mode 1, Mode 2)
# -------------------------------------------------------------
modes_info = [
    (0, "Scenario A: Post-Quantum View-Change (Hybrid / MACs)", "mode0", "upper left"),
    (1, "Scenario B: Zero-Trust Post-Quantum (Live Client Signatures)", "mode1", "upper left"),
    (2, "Scenario C: Simulated Zero-Trust (Replica Verification / No Client Bottleneck)", "mode2", "upper left")
]

for mode, title, suffix, leg_loc in modes_info:
    df_mode = df[df["mode"] == mode]
    fig, ax = plt.subplots(figsize=(8.5, 5.2))
    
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
    ax.legend(frameon=True, loc=leg_loc)
    
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, f"latency_throughput_{suffix}.png"), dpi=300)
    fig.savefig(os.path.join(OUT_DIR, f"latency_throughput_{suffix}.pdf"))
    plt.close(fig)
    print(f"Generated latency_throughput_{suffix}")

# -------------------------------------------------------------
# 2. Maximum Throughput Bar Chart (3-Way: Mode 0 vs Mode 1 vs Mode 2 at 1600 clients)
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
width = 0.26

rects0 = ax.bar(x - width, m0_vals, width, label="Mode 0: PQC View-Change (MACs)", color="#4A90E2", edgecolor="black", alpha=0.85)
rects1 = ax.bar(x,         m1_vals, width, label="Mode 1: Zero-Trust (Client Signed)", color="#E94E77", edgecolor="black", alpha=0.85)
rects2 = ax.bar(x + width, m2_vals, width, label="Mode 2: Replica Verify (No Client Bottleneck)", color="#50E3C2", edgecolor="black", alpha=0.85)

ax.set_ylabel("Sustained Throughput (kops/sec)")
ax.set_title("Maximum Throughput Comparison Across 3 Architectural Modes (1600 Clients)", fontweight="bold")
ax.set_xticks(x)
ax.set_xticklabels(present_algos, rotation=15, ha="right")
ax.legend(frameon=True, loc="upper right")
ax.grid(axis="y")

def autolabel_bar(rects):
    for rect in rects:
        height = rect.get_height()
        ax.annotate(f"{height:.1f}k",
                    xy=(rect.get_x() + rect.get_width() / 2, height),
                    xytext=(0, 3), textcoords="offset points",
                    ha="center", va="bottom", fontsize=7.5, rotation=0)

autolabel_bar(rects0)
autolabel_bar(rects1)
autolabel_bar(rects2)

fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "max_throughput_comparison_3modes.png"), dpi=300)
fig.savefig(os.path.join(OUT_DIR, "max_throughput_comparison_3modes.pdf"))
plt.close(fig)
print("Generated max_throughput_comparison_3modes")

# -------------------------------------------------------------
# 3. Client Bottleneck Breakdown: Mode 1 Collapse vs Mode 2 Server Capacity
# -------------------------------------------------------------
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))

# (a) Throughput Ratio: Mode 2 / Mode 1 (Speedup when removing client signing)
speedup = [m2 / m1 if m1 > 0 else 0 for m1, m2 in zip(m1_vals, m2_vals)]
bars_ratio = ax1.bar(x, speedup, color=[ALGO_COLORS.get(a, "gray") for a in present_algos], edgecolor="black", alpha=0.85)
ax1.set_ylabel("Throughput Ratio (Mode 2 / Mode 1)")
ax1.set_title("(a) Server Capacity vs Live Client Throughput (× Speedup)", fontweight="bold")
ax1.set_xticks(x)
ax1.set_xticklabels(present_algos, rotation=20, ha="right")
ax1.grid(axis="y")
for rect in bars_ratio:
    h = rect.get_height()
    ax1.annotate(f"{h:.1f}×", xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=8.5, fontweight="bold")

# (b) Client CPU Utilization at 1600 clients (Mode 1 vs Mode 2)
cli_cpu_m1 = [c1600[(c1600["mode"] == 1) & (c1600["algorithm"] == a)]["clients_cpu_avg_pct"].mean() for a in present_algos]
cli_cpu_m2 = [c1600[(c1600["mode"] == 2) & (c1600["algorithm"] == a)]["clients_cpu_avg_pct"].mean() for a in present_algos]

w2 = 0.35
rects_c1 = ax2.bar(x - w2/2, cli_cpu_m1, w2, label="Mode 1 (Client Signing)", color="#E94E77", edgecolor="black", alpha=0.85)
rects_c2 = ax2.bar(x + w2/2, cli_cpu_m2, w2, label="Mode 2 (No Client Signing)", color="#50E3C2", edgecolor="black", alpha=0.85)
ax2.set_ylabel("Clients Average CPU Utilization (%)")
ax2.set_title("(b) Client Node CPU Load (1600 Clients)", fontweight="bold")
ax2.set_xticks(x)
ax2.set_xticklabels(present_algos, rotation=20, ha="right")
ax2.legend(frameon=True)
ax2.grid(axis="y")
for rect in rects_c1:
    h = rect.get_height()
    ax2.annotate(f"{h:.1f}%", xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=8)
for rect in rects_c2:
    h = rect.get_height()
    ax2.annotate(f"{h:.1f}%", xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=8)

fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "client_bottleneck_breakdown.png"), dpi=300)
fig.savefig(os.path.join(OUT_DIR, "client_bottleneck_breakdown.pdf"))
plt.close(fig)
print("Generated client_bottleneck_breakdown")

# -------------------------------------------------------------
# 4. Network Bandwidth Utilization (Leader TX MB/s at 1600 clients)
# -------------------------------------------------------------
fig, ax = plt.subplots(figsize=(10.5, 5.2))
tx_vals_m0 = [c1600[(c1600["mode"] == 0) & (c1600["algorithm"] == a)]["leader_tx_MBps"].mean() for a in present_algos]
tx_vals_m1 = [c1600[(c1600["mode"] == 1) & (c1600["algorithm"] == a)]["leader_tx_MBps"].mean() for a in present_algos]
tx_vals_m2 = [c1600[(c1600["mode"] == 2) & (c1600["algorithm"] == a)]["leader_tx_MBps"].mean() for a in present_algos]

rects1 = ax.bar(x - width, tx_vals_m0, width, label="Mode 0: PQC View-Change", color="#4A90E2", edgecolor="black", alpha=0.85)
rects2 = ax.bar(x,         tx_vals_m1, width, label="Mode 1: Zero-Trust", color="#E94E77", edgecolor="black", alpha=0.85)
rects3 = ax.bar(x + width, tx_vals_m2, width, label="Mode 2: Replica Verify", color="#50E3C2", edgecolor="black", alpha=0.85)

ax.set_ylabel("Leader Outgoing Bandwidth (MB/s)")
ax.set_title("Leader Outgoing Network Bandwidth (1600 Clients)", fontweight="bold")
ax.set_xticks(x)
ax.set_xticklabels(present_algos, rotation=15, ha="right")
ax.legend(frameon=True)
ax.grid(axis="y")

for rect in rects1:
    h = rect.get_height()
    ax.annotate(f"{h:.1f}", xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=7.5)
for rect in rects2:
    h = rect.get_height()
    ax.annotate(f"{h:.1f}", xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=7.5)
for rect in rects3:
    h = rect.get_height()
    ax.annotate(f"{h:.1f}", xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=7.5)

fig.tight_layout()
fig.savefig(os.path.join(OUT_DIR, "network_bandwidth_comparison.png"), dpi=300)
fig.savefig(os.path.join(OUT_DIR, "network_bandwidth_comparison.pdf"))
plt.close(fig)
print("Generated network_bandwidth_comparison")

# -------------------------------------------------------------
# 5. Tail Latency (p99 vs p50) in Mode 1 & Mode 2
# -------------------------------------------------------------
fig, ax = plt.subplots(figsize=(10, 5.2))
p50_vals_m1 = [c1600[(c1600["mode"] == 1) & (c1600["algorithm"] == a)]["lat_p50_ms"].mean() for a in present_algos]
p99_vals_m1 = [c1600[(c1600["mode"] == 1) & (c1600["algorithm"] == a)]["lat_p99_ms"].mean() for a in present_algos]

w2 = 0.35
rects1 = ax.bar(x - w2/2, p50_vals_m1, w2, label="Median Latency (p50)", color="#7ED321", edgecolor="black", alpha=0.85)
rects2 = ax.bar(x + w2/2, p99_vals_m1, w2, label="Tail Latency (p99)", color="#D0021B", edgecolor="black", alpha=0.85)

ax.set_ylabel("Latency (ms)")
ax.set_title("Zero-Trust Mode (Mode 1): Median vs Tail Latency (1600 Clients)", fontweight="bold")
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
# 6. CPU Cost per Throughput: CPU Cores per 1k ops/sec
# -------------------------------------------------------------
fig, ax = plt.subplots(figsize=(10, 5.2))
cpu_per_kops_vals_m1 = []

for a in present_algos:
    row1 = c1600[(c1600["mode"] == 1) & (c1600["algorithm"] == a)]
    if not row1.empty and row1["client_ops_sec"].mean() > 0:
        cost = (row1["leader_cpu_pct"].mean() / 100.0 * 40.0) / (row1["client_ops_sec"].mean() / 1000.0)
        cpu_per_kops_vals_m1.append(cost)
    else:
        cpu_per_kops_vals_m1.append(0)

bars = ax.bar(x, cpu_per_kops_vals_m1, width=0.55,
              color=[ALGO_COLORS.get(a, "gray") for a in present_algos],
              edgecolor="black", alpha=0.85)

ax.set_ylabel("CPU Cost (Cores consumed per 1,000 ops/sec)")
ax.set_title("Zero-Trust Mode (Mode 1): Computational Cost per Throughput (1600 Clients)", fontweight="bold")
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
# 9. Cluster Scalability by Committee Size (N=4, 7, 10 across Modes 1 and 2)
# -------------------------------------------------------------
if "n" in df.columns and len(df["n"].dropna().unique()) > 1:
    fig, axes = plt.subplots(2, 2, figsize=(14, 10), sharex=True)
    ((ax1, ax2), (ax3, ax4)) = axes

    # Panel 1: Mode 1 Throughput
    m1 = c1600[c1600["mode"] == 1]
    for algo in ALGOS:
        sub = m1[m1["algorithm"] == algo].groupby("n")["client_ops_sec"].mean().reset_index().sort_values("n")
        if not sub.empty:
            ax1.plot(sub["n"], sub["client_ops_sec"] / 1000.0, marker=ALGO_MARKERS[algo], color=ALGO_COLORS[algo], label=algo, lw=2.2, ms=7)
    ax1.set_title("(a) Mode 1 (Zero-Trust): Throughput vs Committee Size", fontweight="bold")
    ax1.set_ylabel("Throughput (kops/s)")
    ax1.set_xticks([4, 7, 10])
    ax1.set_xticklabels(["N=4 (f=1)", "N=7 (f=2)", "N=10 (f=3)"])
    ax1.grid(True, linestyle="--", alpha=0.5)
    ax1.legend(loc="center right", frameon=True, fontsize=9)

    # Panel 2: Mode 1 Latency
    for algo in ALGOS:
        sub = m1[m1["algorithm"] == algo].groupby("n")["lat_avg_ms"].mean().reset_index().sort_values("n")
        if not sub.empty:
            ax2.plot(sub["n"], sub["lat_avg_ms"], marker=ALGO_MARKERS[algo], color=ALGO_COLORS[algo], label=algo, lw=2.2, ms=7)
    ax2.set_title("(b) Mode 1 (Zero-Trust): Latency vs Committee Size", fontweight="bold")
    ax2.set_ylabel("Avg Latency (ms)")
    ax2.set_xticks([4, 7, 10])
    ax2.set_xticklabels(["N=4 (f=1)", "N=7 (f=2)", "N=10 (f=3)"])
    ax2.grid(True, linestyle="--", alpha=0.5)

    # Panel 3: Mode 2 Throughput
    m2 = c1600[c1600["mode"] == 2]
    for algo in ALGOS:
        sub = m2[m2["algorithm"] == algo].groupby("n")["client_ops_sec"].mean().reset_index().sort_values("n")
        if not sub.empty:
            ax3.plot(sub["n"], sub["client_ops_sec"] / 1000.0, marker=ALGO_MARKERS[algo], color=ALGO_COLORS[algo], label=algo, lw=2.2, ms=7)
    ax3.set_title("(c) Mode 2 (Server Capacity): Throughput vs Committee Size", fontweight="bold")
    ax3.set_xlabel("Committee Size (Replicas N / Tolerated Faults f)")
    ax3.set_ylabel("Throughput (kops/s)")
    ax3.set_xticks([4, 7, 10])
    ax3.set_xticklabels(["N=4 (f=1)", "N=7 (f=2)", "N=10 (f=3)"])
    ax3.grid(True, linestyle="--", alpha=0.5)

    # Panel 4: Mode 2 Latency
    for algo in ALGOS:
        sub = m2[m2["algorithm"] == algo].groupby("n")["lat_avg_ms"].mean().reset_index().sort_values("n")
        if not sub.empty:
            ax4.plot(sub["n"], sub["lat_avg_ms"], marker=ALGO_MARKERS[algo], color=ALGO_COLORS[algo], label=algo, lw=2.2, ms=7)
    ax4.set_title("(d) Mode 2 (Server Capacity): Latency vs Committee Size", fontweight="bold")
    ax4.set_xlabel("Committee Size (Replicas N / Tolerated Faults f)")
    ax4.set_ylabel("Avg Latency (ms)")
    ax4.set_xticks([4, 7, 10])
    ax4.set_xticklabels(["N=4 (f=1)", "N=7 (f=2)", "N=10 (f=3)"])
    ax4.grid(True, linestyle="--", alpha=0.5)

    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, "cluster_scalability_by_n.png"), dpi=300)
    fig.savefig(os.path.join(OUT_DIR, "cluster_scalability_by_n.pdf"))
    plt.close(fig)
    print("Generated cluster_scalability_by_n")

# -------------------------------------------------------------
# 10. Fault-Injection View Change Failover Recovery
# -------------------------------------------------------------
vc_csv = os.path.join(HERE, "results", "view_change_failover_results.csv")
if os.path.exists(vc_csv):
    df_vc = pd.read_csv(vc_csv)
    df_vc = df_vc[df_vc["total_ms"] > 0].sort_values("total_ms")
    
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    colors = [ALGO_COLORS.get(a, "#333333") for a in df_vc["algorithm"]]
    
    # Plot Total Recovery Time (converted to seconds)
    bars = ax.bar(df_vc["algorithm"], df_vc["total_ms"] / 1000.0, color=colors, width=0.55, edgecolor="black", alpha=0.88)
    
    # Annotations
    for bar, (_, row) in zip(bars, df_vc.iterrows()):
        h = bar.get_height()
        ax.annotate(f"{h:.2f} s\n({row['total_ms']:.0f} ms)",
                    xy=(bar.get_x() + bar.get_width() / 2, h),
                    xytext=(0, 4), textcoords="offset points",
                    ha="center", va="bottom", fontsize=9, fontweight="bold")
    
    ax.axhline(2.0, color="gray", linestyle=":", lw=1.5, label="Consensus Inactivity Timeout (2.0s)")
    ax.set_ylabel("Leader Failover & Recovery Time (seconds)")
    ax.set_title("Live Distributed Leader Crash Failover Recovery (Fault Injection: SIGKILL on Leader 0)", fontweight="bold")
    ax.set_ylim(0, max(df_vc["total_ms"] / 1000.0) * 1.25)
    ax.grid(True, linestyle="--", alpha=0.4, axis="y")
    ax.legend(loc="upper left", frameon=True)

    # Inset callout box
    props = dict(boxstyle='round,pad=0.5', facecolor='wheat', alpha=0.3)
    callout = (
        "Fault Injection Scenario:\n"
        "• 4 Replicas (N=4, f=1), continuous load (400 clients)\n"
        "• Leader 0 killed abruptly via SIGKILL\n"
        "• Replicas 1,2,3 exchange STOP + 2f+1 proofs\n"
        "• Quorum verification: <0.1 ms for ALL algorithms\n"
        "• ML-DSA-44 achieves fastest recovery (4.50 s)"
    )
    ax.text(0.98, 0.52, callout, transform=ax.transAxes, fontsize=8.5,
            verticalalignment='top', horizontalalignment='right', bbox=props)

    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, "view_change_failover_recovery.png"), dpi=300)
    fig.savefig(os.path.join(OUT_DIR, "view_change_failover_recovery.pdf"))
    plt.close(fig)
    print("Generated view_change_failover_recovery")

print("All publication-ready plots generated in cloudlab/results/plots/")

#!/usr/bin/env python3
"""QBFT-Smart TCC Results Plotter.

Generates publication-quality charts from experiments/results/summary_metrics.csv:
1. Throughput vs Node Count (N = 1, 4, 7, 10, 16)
2. Latency vs Node Count (N = 1, 4, 7, 10, 16)
3. Scalability Penalty Relative to Baseline (N=1)

Outputs both PNG and vector PDF for inclusion in LaTeX / Word TCC thesis documents.
"""

import argparse
import csv
from pathlib import Path
import matplotlib.pyplot as plt

# Visual style for academic publications
plt.rcParams.update(
    {
        "font.family": "serif",
        "font.size": 11,
        "axes.labelsize": 12,
        "axes.titlesize": 13,
        "xtick.labelsize": 11,
        "ytick.labelsize": 11,
        "legend.fontsize": 10,
        "figure.titlesize": 14,
        "grid.color": "#e0e0e0",
        "grid.linestyle": "--",
        "grid.linewidth": 0.7,
    }
)

ALGO_COLORS = {
    "ECDSA": "#2b5c8f",  # Classic blue
    "RSA": "#4a7c59",  # Slate green
    "Falcon-512": "#d95f02",  # Vivid orange
    "ML-DSA-65": "#7570b3",  # Muted purple
    "SLH-DSA": "#e7298a",  # Deep magenta
}

ALGO_MARKERS = {
    "ECDSA": "o",
    "RSA": "s",
    "Falcon-512": "^",
    "ML-DSA-65": "D",
    "SLH-DSA": "X",
}


def load_metrics(csv_path):
    data = {}
    with open(csv_path, mode="r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row.get("status", "SUCCESS") != "SUCCESS":
                continue
            algo = row["algorithm"]
            n = int(row["node_count"])
            tp = float(row.get("throughput_ops_sec", 0.0))
            lat = float(row.get("avg_latency_ms", 0.0))
            p99 = float(row.get("p99_latency_ms", lat))
            bw = float(row.get("net_bandwidth_mbps", 0.0))
            b_op = float(row.get("bytes_per_op", 0.0))
            p_us = float(row.get("propose_latency_us", 0.0))
            w_us = float(row.get("write_latency_us", 0.0))
            a_us = float(row.get("accept_latency_us", 0.0))

            if algo not in data:
                data[algo] = {}
            if n not in data[algo]:
                data[algo][n] = {
                    "throughput": [],
                    "latency": [],
                    "p99_latency": [],
                    "bandwidth": [],
                    "bytes_per_op": [],
                    "propose_us": [],
                    "write_us": [],
                    "accept_us": [],
                }
            data[algo][n]["throughput"].append(tp)
            data[algo][n]["latency"].append(lat)
            data[algo][n]["p99_latency"].append(p99)
            data[algo][n]["bandwidth"].append(bw)
            data[algo][n]["bytes_per_op"].append(b_op)
            data[algo][n]["propose_us"].append(p_us)
            data[algo][n]["write_us"].append(w_us)
            data[algo][n]["accept_us"].append(a_us)

    # Average metrics per N
    processed = {}
    for algo, nodes_dict in data.items():
        sorted_nodes = sorted(nodes_dict.keys())
        processed[algo] = {
            "nodes": sorted_nodes,
            "throughput": [
                sum(nodes_dict[n]["throughput"]) / len(nodes_dict[n]["throughput"])
                for n in sorted_nodes
            ],
            "latency": [
                sum(nodes_dict[n]["latency"]) / len(nodes_dict[n]["latency"])
                for n in sorted_nodes
            ],
            "p99_latency": [
                sum(nodes_dict[n]["p99_latency"]) / len(nodes_dict[n]["p99_latency"])
                for n in sorted_nodes
            ],
            "bandwidth": [
                sum(nodes_dict[n]["bandwidth"]) / len(nodes_dict[n]["bandwidth"])
                for n in sorted_nodes
            ],
            "bytes_per_op": [
                sum(nodes_dict[n]["bytes_per_op"]) / len(nodes_dict[n]["bytes_per_op"])
                for n in sorted_nodes
            ],
            "propose_us": [
                sum(nodes_dict[n]["propose_us"]) / len(nodes_dict[n]["propose_us"])
                for n in sorted_nodes
            ],
            "write_us": [
                sum(nodes_dict[n]["write_us"]) / len(nodes_dict[n]["write_us"])
                for n in sorted_nodes
            ],
            "accept_us": [
                sum(nodes_dict[n]["accept_us"]) / len(nodes_dict[n]["accept_us"])
                for n in sorted_nodes
            ],
        }
    return processed


def plot_throughput(data, output_dir):
    fig, ax = plt.subplots(figsize=(7, 4.5), dpi=300)

    for algo, metrics in data.items():
        color = ALGO_COLORS.get(algo, "#333333")
        marker = ALGO_MARKERS.get(algo, "o")
        ax.plot(
            metrics["nodes"],
            metrics["throughput"],
            label=algo,
            color=color,
            marker=marker,
            linewidth=2,
            markersize=7,
        )

    ax.set_title("Consensus Throughput vs Node Count ($N$)")
    ax.set_xlabel("Number of Nodes ($N$)")
    ax.set_ylabel("Throughput (Operations / sec)")
    ax.set_xticks([1, 4, 7, 10, 16])
    ax.grid(True)
    ax.legend(frameon=True, loc="best")
    plt.tight_layout()

    out_png = output_dir / "throughput_vs_nodes.png"
    out_pdf = output_dir / "throughput_vs_nodes.pdf"
    fig.savefig(out_png)
    fig.savefig(out_pdf)
    plt.close(fig)
    print(f"  [Saved] {out_png}")
    print(f"  [Saved] {out_pdf}")


def plot_latency(data, output_dir):
    fig, ax = plt.subplots(figsize=(7, 4.5), dpi=300)

    for algo, metrics in data.items():
        color = ALGO_COLORS.get(algo, "#333333")
        marker = ALGO_MARKERS.get(algo, "o")
        ax.plot(
            metrics["nodes"],
            metrics["latency"],
            label=algo,
            color=color,
            marker=marker,
            linewidth=2,
            markersize=7,
        )

    ax.set_title("Average Client Latency vs Node Count ($N$)")
    ax.set_xlabel("Number of Nodes ($N$)")
    ax.set_ylabel("Average Latency (ms)")
    ax.set_xticks([1, 4, 7, 10, 16])
    ax.grid(True)
    ax.legend(frameon=True, loc="best")
    plt.tight_layout()

    out_png = output_dir / "latency_vs_nodes.png"
    out_pdf = output_dir / "latency_vs_nodes.pdf"
    fig.savefig(out_png)
    fig.savefig(out_pdf)
    plt.close(fig)
    print(f"  [Saved] {out_png}")
    print(f"  [Saved] {out_pdf}")


def plot_bandwidth(data, output_dir):
    fig, ax = plt.subplots(figsize=(7, 4.5), dpi=300)

    has_data = False
    for algo, metrics in data.items():
        if any(b > 0 for b in metrics["bandwidth"]):
            has_data = True
            color = ALGO_COLORS.get(algo, "#333333")
            marker = ALGO_MARKERS.get(algo, "o")
            ax.plot(
                metrics["nodes"],
                metrics["bandwidth"],
                label=algo,
                color=color,
                marker=marker,
                linewidth=2,
                markersize=7,
            )

    if has_data:
        ax.set_title("Network Bandwidth Usage vs Node Count ($N$)")
        ax.set_xlabel("Number of Nodes ($N$)")
        ax.set_ylabel("Bandwidth (Mbps)")
        ax.set_xticks([1, 4, 7, 10, 16])
        ax.grid(True)
        ax.legend(frameon=True, loc="best")
        plt.tight_layout()

        out_png = output_dir / "bandwidth_vs_nodes.png"
        out_pdf = output_dir / "bandwidth_vs_nodes.pdf"
        fig.savefig(out_png)
        fig.savefig(out_pdf)
        plt.close(fig)
        print(f"  [Saved] {out_png}")
        print(f"  [Saved] {out_pdf}")
    else:
        plt.close(fig)


def plot_bytes_per_op(data, output_dir):
    fig, ax = plt.subplots(figsize=(7, 4.5), dpi=300)

    has_data = False
    for algo, metrics in data.items():
        if any(b > 0 for b in metrics["bytes_per_op"]):
            has_data = True
            color = ALGO_COLORS.get(algo, "#333333")
            marker = ALGO_MARKERS.get(algo, "o")
            ax.plot(
                metrics["nodes"],
                metrics["bytes_per_op"],
                label=algo,
                color=color,
                marker=marker,
                linewidth=2,
                markersize=7,
            )

    if has_data:
        ax.set_title("Network Data Transferred per Operation vs Node Count ($N$)")
        ax.set_xlabel("Number of Nodes ($N$)")
        ax.set_ylabel("Bytes / Operation")
        ax.set_xticks([1, 4, 7, 10, 16])
        ax.grid(True)
        ax.legend(frameon=True, loc="best")
        plt.tight_layout()

        out_png = output_dir / "bytes_per_op_vs_nodes.png"
        out_pdf = output_dir / "bytes_per_op_vs_nodes.pdf"
        fig.savefig(out_png)
        fig.savefig(out_pdf)
        plt.close(fig)
        print(f"  [Saved] {out_png}")
        print(f"  [Saved] {out_pdf}")
    else:
        plt.close(fig)


def plot_scalability(data, output_dir):
    fig, ax = plt.subplots(figsize=(7, 4.5), dpi=300)

    for algo, metrics in data.items():
        if 1 not in metrics["nodes"]:
            continue
        base_tp = metrics["throughput"][metrics["nodes"].index(1)]
        if base_tp <= 0:
            continue
        color = ALGO_COLORS.get(algo, "#333333")
        marker = ALGO_MARKERS.get(algo, "o")
        norm_tp = [(tp / base_tp) * 100.0 for tp in metrics["throughput"]]
        ax.plot(
            metrics["nodes"],
            norm_tp,
            label=algo,
            color=color,
            marker=marker,
            linewidth=2,
            markersize=7,
        )

    ax.set_title("Normalized Throughput vs Cluster Size ($N$)")
    ax.set_xlabel("Number of Nodes ($N$)")
    ax.set_ylabel("Retained Throughput (% of Baseline $N=1$)")
    ax.set_xticks([1, 4, 7, 10, 16])
    ax.set_ylim(0, 105)
    ax.grid(True)
    ax.legend(frameon=True, loc="lower left")
    plt.tight_layout()

    out_png = output_dir / "normalized_throughput_vs_nodes.png"
    out_pdf = output_dir / "normalized_throughput_vs_nodes.pdf"
    fig.savefig(out_png)
    fig.savefig(out_pdf)
    plt.close(fig)
    print(f"  [Saved] {out_png}")
    print(f"  [Saved] {out_pdf}")


def plot_phases(data, output_dir, target_n=4):
    """Stacked bar chart of consensus phases (Propose, Write, Accept) at a chosen node count (e.g. N=4)."""
    import numpy as np

    algos = [a for a in data.keys() if target_n in data[a]["nodes"]]
    if not algos:
        return

    prop_vals = []
    write_vals = []
    accept_vals = []

    for a in algos:
        idx = data[a]["nodes"].index(target_n)
        prop_vals.append(data[a]["propose_us"][idx])
        write_vals.append(data[a]["write_us"][idx])
        accept_vals.append(data[a]["accept_us"][idx])

    if not (any(p > 0 for p in prop_vals) or any(w > 0 for w in write_vals) or any(acc > 0 for acc in accept_vals)):
        return

    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=300)
    x = np.arange(len(algos))
    width = 0.55

    p1 = ax.bar(x, prop_vals, width, label="Propose Phase", color="#4575b4")
    p2 = ax.bar(x, write_vals, width, bottom=prop_vals, label="Write Phase", color="#fdae61")
    bottom_aw = [p + w for p, w in zip(prop_vals, write_vals)]
    p3 = ax.bar(x, accept_vals, width, bottom=bottom_aw, label="Accept Phase", color="#d73027")

    ax.set_title(f"Consensus Phase Latency Breakdown ($N={target_n}, f=1$)")
    ax.set_xlabel("Cryptographic Algorithm")
    ax.set_ylabel("Latency (µs)")
    ax.set_xticks(x)
    ax.set_xticklabels(algos)
    ax.legend(loc="upper left")
    ax.grid(axis="y", linestyle="--", alpha=0.7)
    plt.tight_layout()

    out_png = output_dir / f"phase_breakdown_N{target_n}.png"
    out_pdf = output_dir / f"phase_breakdown_N{target_n}.pdf"
    fig.savefig(out_png)
    fig.savefig(out_pdf)
    plt.close(fig)
    print(f"  [Saved] {out_png}")
    print(f"  [Saved] {out_pdf}")


def generate_demo_csv(demo_csv_path):
    """Generates synthetic experimental data for previewing plots."""
    demo_csv_path.parent.mkdir(parents=True, exist_ok=True)
    nodes = [1, 4, 7, 10, 16]
    algos = ["ECDSA", "RSA", "Falcon-512", "ML-DSA-65", "SLH-DSA"]

    # Realistic base profiles
    base_tp = {
        "ECDSA": 2800,
        "RSA": 2300,
        "Falcon-512": 2650,
        "ML-DSA-65": 2200,
        "SLH-DSA": 1100,
    }
    # Degradation factor as N scales
    deg = {
        "ECDSA": 0.035,
        "RSA": 0.045,
        "Falcon-512": 0.040,
        "ML-DSA-65": 0.055,
        "SLH-DSA": 0.095,
    }

    with open(demo_csv_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "timestamp",
            "algorithm",
            "node_count",
            "faults_f",
            "benchmark_type",
            "num_operations",
            "request_size_bytes",
            "total_duration_sec",
            "throughput_ops_sec",
            "avg_latency_ms",
            "p50_latency_ms",
            "p90_latency_ms",
            "p95_latency_ms",
            "p99_latency_ms",
            "status",
        ])
        for algo in algos:
            for n in nodes:
                f_faults = {1: 0, 4: 1, 7: 2, 10: 3, 16: 5}[n]
                tp = base_tp[algo] / (1.0 + deg[algo] * (n - 1) ** 1.3)
                lat = 1000.0 / tp * (1.0 + 0.15 * n)
                p99 = lat * 1.8
                writer.writerow([
                    "2026-09-07T14:00:00",
                    algo,
                    n,
                    f_faults,
                    "counter",
                    1000,
                    256,
                    f"{1000 / tp:.2f}",
                    f"{tp:.1f}",
                    f"{lat:.2f}",
                    f"{lat * 0.9:.2f}",
                    f"{lat * 1.4:.2f}",
                    f"{lat * 1.6:.2f}",
                    f"{p99:.2f}",
                    "SUCCESS",
                ])
    print(f"Generated sample benchmark data in {demo_csv_path}")


def main():
    parser = argparse.ArgumentParser(description="Plot QBFT-Smart TCC results")
    parser.add_argument(
        "--csv",
        type=str,
        default="experiments/results/summary_metrics.csv",
        help="Path to summary_metrics.csv",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="experiments/results/plots",
        help="Directory to save generated charts",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Generate synthetic benchmark preview data and plots",
    )

    args = parser.parse_args()
    csv_path = Path(args.csv)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    if args.demo:
        generate_demo_csv(csv_path)

    if not csv_path.exists() or csv_path.stat().st_size == 0:
        print(
            f"[INFO] No results found at {csv_path}. Run with '--demo' to preview sample plots."
        )
        return

    data = load_metrics(csv_path)
    if not data:
        print("[WARNING] CSV file does not contain valid experiment entries.")
        return

    print("Generating TCC publication plots...")
    plot_throughput(data, output_dir)
    plot_latency(data, output_dir)
    plot_bandwidth(data, output_dir)
    plot_bytes_per_op(data, output_dir)
    plot_scalability(data, output_dir)
    plot_phases(data, output_dir, target_n=4)
    plot_phases(data, output_dir, target_n=16)
    print("Done! Charts ready for your TCC.")


if __name__ == "__main__":
    main()

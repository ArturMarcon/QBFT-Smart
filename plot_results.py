import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import os

# Create plots directory
os.makedirs('experiments/results/plots', exist_ok=True)

# Load data
csv_file = 'experiments/results/summary_metrics_batch_20260907_211535.csv'
df = pd.read_csv(csv_file, skiprows=1)

# Filter out failed runs just in case, though they should all be SUCCESS
df = df[df['status'] == 'SUCCESS']

# Set style
sns.set_theme(style="whitegrid")
markers = ['o', 's', '^', 'v', 'D', 'p', '*', 'h', 'X']

# 1. Throughput vs Node Count
plt.figure(figsize=(10, 6))
sns.lineplot(
    data=df, 
    x='node_count', 
    y='throughput_ops_sec', 
    hue='algorithm', 
    style='algorithm',
    markers=markers,
    dashes=False,
    linewidth=2.5,
    markersize=8
)
plt.title('Throughput vs Cluster Size (100 Operations)', fontsize=14)
plt.xlabel('Number of Nodes (N)', fontsize=12)
plt.ylabel('Throughput (ops/sec)', fontsize=12)
plt.xticks(df['node_count'].unique())
plt.yscale('log') # Use log scale for throughput because of SLH-DSA
plt.legend(bbox_to_anchor=(1.05, 1), loc='upper left')
plt.tight_layout()
plt.savefig('experiments/results/plots/throughput_vs_nodes.png', dpi=300)
plt.close()

# 2. Latency vs Node Count
plt.figure(figsize=(10, 6))
sns.lineplot(
    data=df, 
    x='node_count', 
    y='avg_latency_ms', 
    hue='algorithm', 
    style='algorithm',
    markers=markers,
    dashes=False,
    linewidth=2.5,
    markersize=8
)
plt.title('Average Latency vs Cluster Size (100 Operations)', fontsize=14)
plt.xlabel('Number of Nodes (N)', fontsize=12)
plt.ylabel('Average Latency (ms)', fontsize=12)
plt.xticks(df['node_count'].unique())
plt.yscale('log') # Use log scale for latency because of SLH-DSA
plt.legend(bbox_to_anchor=(1.05, 1), loc='upper left')
plt.tight_layout()
plt.savefig('experiments/results/plots/latency_vs_nodes.png', dpi=300)
plt.close()

print("Plots generated in experiments/results/plots/")

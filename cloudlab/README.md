# QBFT-Smart CloudLab Benchmarking Guide (TCC)

This directory contains the complete automated infrastructure to evaluate the scalability and performance impact of **Post-Quantum Cryptography (PQC)** in **QBFT-SMaRt** across node counts **$N \in \{1, 4, 7, 10, 16\}$** using bare-metal machines on **CloudLab**.

---

## 1. Directory Structure

```
cloudlab/
├── profile.py         # CloudLab GENI RSpec profile (allocates 17 nodes on 10Gbps LAN)
├── orchestrator.py    # Master automation script (config generator, runner, metric logger)
├── plot_results.py    # Generates publication-quality charts (PNG & vector PDF) for your TCC
├── nodes.json         # Cluster IP configuration & SSH credentials
└── README.md          # This operational guide
```

---

## 2. Step-by-Step Instructions

### Step 1: Instantiate the CloudLab Slice
1. Log into your account at [cloudlab.us](https://www.cloudlab.us/).
2. Navigate to **Experiments** $\to$ **Create Experiment Profile**.
3. Set a name (e.g., `qbft-smart-pqc-scaling`).
4. Paste or upload the contents of [`cloudlab/profile.py`](profile.py).
5. Click **Instantiate Profile**:
   * **Cluster**: Choose an available cluster with bare-metal machines (e.g., **Utah** `c6525-100g` / `xl170`, or **Wisconsin** `c220g5`).
   * **Number of Replicas**: Leave at default `16` (allocates `node0` to `node15` plus `client`, total 17 nodes).
6. Wait for all 17 nodes to turn **Ready** (green checkmark).

---

### Step 2: Connect to the Client / Orchestrator Node
CloudLab provides an SSH command for each node in the experiment overview page.
SSH into the **client** node:

```bash
ssh <your_cloudlab_username>@client.<experiment_name>.<cluster>.cloudlab.us
```

Once inside the `client` node, clone your QBFT-Smart repository:
```bash
git clone https://github.com/ArturMarcon/QBFT-Smart.git
cd QBFT-Smart
```

Build the distribution package on the client node:
```bash
./gradlew installDist
```

---

### Step 3: Configure Cluster Settings & Check Connectivity

1. Open [`cloudlab/nodes.json`](nodes.json) and set your CloudLab username:
   ```json
   {
     "ssh_user": "your_cloudlab_username",
     "ssh_key": "~/.ssh/id_rsa",
     "client_ip": "10.10.1.17",
     "replica_ips": [
       "10.10.1.1", "10.10.1.2", "10.10.1.3", "10.10.1.4",
       "10.10.1.5", "10.10.1.6", "10.10.1.7", "10.10.1.8",
       "10.10.1.9", "10.10.1.10", "10.10.1.11", "10.10.1.12",
       "10.10.1.13", "10.10.1.14", "10.10.1.15", "10.10.1.16"
     ]
   }
   ```

2. Test SSH connectivity to all 17 cluster nodes:
   ```bash
   python3 cloudlab/orchestrator.py --check-nodes
   ```
   *(All nodes should report `[OK] connected` over the private 10.10.1.x network).*

3. Distribute the compiled library and configuration files to all replica machines:
   ```bash
   python3 cloudlab/orchestrator.py --sync-code
   ```

---

### Step 4: Run Experiments

#### A. Dry Run (Recommended first step)
Verify the test plan without starting any servers:
```bash
python3 cloudlab/orchestrator.py --dry-run
```

#### B. Full Automated Campaign
Run all algorithms (`ECDSA`, `RSA`, `Falcon-512`, `ML-DSA-65`, `SLH-DSA`) across all node sizes ($N = 1, 4, 7, 10, 16$):
```bash
python3 cloudlab/orchestrator.py --ops 1000 --repetitions 3
```

#### C. Running Targeted Subsets
To run specific algorithms or node counts:
```bash
# Test only Falcon-512 and ECDSA on N=1 and N=4
python3 cloudlab/orchestrator.py --sizes 1 4 --algos ECDSA Falcon-512 --ops 1000

# Test microbenchmark with 5 concurrent client threads
python3 cloudlab/orchestrator.py --bench microbenchmark --sizes 1 4 7 10 16 --ops 2000
```

---

### Step 5: Generate TCC Plots

Once experiments complete, run the plotting script:
```bash
python3 cloudlab/plot_results.py
```

The script processes `experiments/results/summary_metrics.csv` and outputs publication-ready figures to `experiments/results/plots/`:
* `throughput_vs_nodes.pdf` & `.png` $\to$ Throughput scaling curve ($N=1$ to $N=16$)
* `latency_vs_nodes.pdf` & `.png` $\to$ Average client latency scaling curve

These `.pdf` files can be directly embedded into your LaTeX or Word TCC document (`\includegraphics{throughput_vs_nodes.pdf}`).

---

### 3. Key Operational Rules & Troubleshooting

1. **Emergency Stop**:
   If an experiment is interrupted or an unhandled JVM remains running on nodes:
   ```bash
   python3 cloudlab/orchestrator.py --kill
   ```
2. **View Cache (`currentView`)**:
   The orchestrator automatically removes `config/currentView` on all nodes prior to every run. If running manually, always remember `rm -f config/currentView`.
3. **Timeout Adjustments**:
   For `SLH-DSA` at $N=16$, quorum verifications are CPU-intensive. The orchestrator automatically sets `system.totalordermulticast.timeout = 15000` to prevent unnecessary leader change timeouts.

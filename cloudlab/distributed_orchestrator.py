#!/usr/bin/env python3
import os
import sys
import subprocess
import time
import re

# CloudLab Node assignments
# Up to 10 dedicated replicas (node0 to node9)
ALL_REPLICAS = [f"10.10.1.{i + 1}" for i in range(10)]
# 4 dedicated client load generators (node10 to node13)
CLIENT_NODES = ["10.10.1.11", "10.10.1.12", "10.10.1.13", "10.10.1.14"]
REPLICA_NODES = ALL_REPLICAS[:4]
REMOTE_DIR = "/proj/ddc-PG0/Marcon/QBFT-Smart"
DIST_DIR = f"{REMOTE_DIR}/build/install/QBFT-Smart"

MONITOR_SCRIPT = f"{REMOTE_DIR}/cloudlab/monitor.py"
MON_DIR = f"{REMOTE_DIR}/cloudlab/results/monitor_tmp"
NODE_NAMES = [f"replica{i}" for i in range(len(REPLICA_NODES))] + [f"client{i}" for i in range(len(CLIENT_NODES))]
WARMUP_SEC = 30
DURATION_SEC = 60

def set_cluster_size(n):
    global REPLICA_NODES, NODE_NAMES
    REPLICA_NODES = ALL_REPLICAS[:n]
    NODE_NAMES = [f"replica{i}" for i in range(len(REPLICA_NODES))] + [f"client{i}" for i in range(len(CLIENT_NODES))]

def run_cmd(cmd):
    print(f"Running: {cmd}")
    subprocess.run(cmd, shell=True, check=True)

def ssh(ip, remote_cmd, **kw):
    return subprocess.run(f"ssh -A -o StrictHostKeyChecking=no -o ConnectTimeout=5 {os.environ.get('USER')}@{ip} '{remote_cmd}'", shell=True, **kw)

def stop_monitors():
    for ip in REPLICA_NODES + CLIENT_NODES:
        ssh(ip, 'pkill -TERM -f "cloudlab/[m]onitor.py" || true', stderr=subprocess.DEVNULL)

def start_monitors():
    print("Starting CPU/network monitors on all nodes...")
    os.makedirs(MON_DIR, exist_ok=True)
    for name in NODE_NAMES:
        p = f"{MON_DIR}/{name}.csv"
        if os.path.exists(p):
            os.remove(p)
    for name, ip in zip(NODE_NAMES, REPLICA_NODES + CLIENT_NODES):
        subprocess.run(f"ssh -f -o StrictHostKeyChecking=no {os.environ.get('USER')}@{ip} "
                       f"'nohup python3 {MONITOR_SCRIPT} {MON_DIR}/{name}.csv 1 </dev/null >/dev/null 2>&1 &'", shell=True)

def summarize_monitors(window):
    """Average CPU %, rx/tx MB/s per node over the stable measurement window."""
    t_lo, t_hi = window
    stats = {}
    for name in NODE_NAMES:
        p = f"{MON_DIR}/{name}.csv"
        if not os.path.exists(p):
            continue
        rows = []
        with open(p) as f:
            for line in f:
                if line.startswith("#") or line.startswith("timestamp"):
                    continue
                parts = line.strip().split(",")
                if len(parts) >= 4 and t_lo <= float(parts[0]) <= t_hi:
                    rows.append([float(x) for x in parts[1:4]])
        if rows:
            n = len(rows)
            stats[name] = {"cpu": sum(r[0] for r in rows) / n, "cpu_max": max(r[0] for r in rows),
                           "rx": sum(r[1] for r in rows) / n, "tx": sum(r[2] for r in rows) / n}
    if stats:
        print(" RESOURCE USAGE (stable window):   node       CPU%avg  CPU%max   rx MB/s   tx MB/s")
        for name, s in stats.items():
            print(f"                                   {name:<9} {s['cpu']:7.1f}  {s['cpu_max']:7.1f}  {s['rx']:8.2f}  {s['tx']:8.2f}")
    else:
        print("[WARN] no monitor samples found in the measurement window")
    return stats

def kill_all():
    print("Killing lingering processes on all nodes...")
    all_nodes = REPLICA_NODES + CLIENT_NODES
    for ip in all_nodes:
        cmd = f"ssh -A -o StrictHostKeyChecking=no -o ConnectTimeout=5 {os.environ.get('USER')}@{ip} 'pkill -9 -f \"[b]ftsmart\" || true; pkill -TERM -f \"cloudlab/[m]onitor.py\" || true; rm -f {DIST_DIR}/config/currentView'"
        subprocess.run(cmd, shell=True, stderr=subprocess.DEVNULL)
    print("Waiting 5 seconds for old TCP sockets to clear (TIME_WAIT)...")
    time.sleep(5)

def generate_config(use_signatures, algo, num_replicas=4):
    print(f"Configuring system for useSignatures={use_signatures}, algorithm={algo}, replicas={num_replicas}...")
    f_faults = (num_replicas - 1) // 3
    # Update system.config locally before we sync it
    with open(f"{DIST_DIR}/config/system.config", "r") as f:
        content = f.read()
    
    content = re.sub(r"system\.communication\.useSignatures\s*=.*", f"system.communication.useSignatures = {use_signatures}", content)
    content = re.sub(r"system\.communication\.defaultkeys\s*=.*", "system.communication.defaultkeys = true", content)
    content = re.sub(r"system\.communication\.cryptoProfile\s*=.*", f"system.communication.cryptoProfile = {algo}", content)
    content = re.sub(r"system\.totalordermulticast\.maxbatchsize\s*=.*", "system.totalordermulticast.maxbatchsize = 2048", content)
    content = re.sub(r"system\.servers\.num\s*=.*", f"system.servers.num = {num_replicas}", content)
    content = re.sub(r"system\.servers\.f\s*=.*", f"system.servers.f = {f_faults}", content)
    initial_view = ",".join(str(i) for i in range(num_replicas))
    content = re.sub(r"system\.initial\.view\s*=.*", f"system.initial.view = {initial_view}", content)
    
    with open(f"{DIST_DIR}/config/system.config", "w") as f:
        f.write(content)

    print(f"Generating hosts.config for {num_replicas} replicas...")
    hosts_lines = ["# Automatically generated", "# server id, address and port"]
    for i in range(num_replicas):
        hosts_lines.append(f"{i} {REPLICA_NODES[i]} 11000 11001")
    hosts_lines.append("1001 127.0.0.1 11100")
    hosts_lines.append("7001 127.0.0.1 11101\n")
    with open(f"{DIST_DIR}/config/hosts.config", "w") as f:
        f.write("\n".join(hosts_lines))

def start_replicas(use_signatures):
    print(f"Starting {len(REPLICA_NODES)} Replicas...")
    sign_arg = "nosig" if (use_signatures == 0 or use_signatures == 2) else "default"
    for i, ip in enumerate(REPLICA_NODES):
        cmd = f"ssh -f -A -o StrictHostKeyChecking=no {os.environ.get('USER')}@{ip} 'cd {DIST_DIR} && ulimit -n 65536 && nohup ./smartrun.sh bftsmart.demo.microbenchmarks.ThroughputLatencyServer {i} 500 128 1024 false {sign_arg} </dev/null > server_{i}.log 2>&1 &'"
        subprocess.Popen(cmd, shell=True)
    time.sleep(10 + len(REPLICA_NODES)) # wait for replicas to initialize

CLIENT_ID_BASE = 7000
CLIENT_ID_STRIDE = 1000  # IDs per client node; must exceed clients_per_node to avoid ID collisions

def client_base_id(i):
    return CLIENT_ID_BASE + i * CLIENT_ID_STRIDE

def run_distributed_clients(total_clients, use_signatures):
    print(f"Launching {total_clients} clients across 4 distributed nodes...")
    clients_per_node = max(1, total_clients // len(CLIENT_NODES))
    
    processes = []
    # In Mode 0 and Mode 2, clients do not sign requests (nosig); in Mode 1 they sign (default)
    sign_arg = "nosig" if (use_signatures == 0 or use_signatures == 2) else "default"
    launch_time = time.time()
    for i, ip in enumerate(CLIENT_NODES):
        client_id = client_base_id(i)
        # remove stale latency/log files (DIST_DIR is on the shared /proj NFS mount)
        for stale in (f"{DIST_DIR}/latencies_{client_id}.txt", f"{DIST_DIR}/client_{i}.log"):
            if os.path.exists(stale):
                os.remove(stale)
        # 60 second duration (incl. 30 second warmup), 0 byte payload
        cmd = f"ssh -A -o StrictHostKeyChecking=no {os.environ.get('USER')}@{ip} 'cd {DIST_DIR} && ulimit -n 65536 && ./smartrun.sh bftsmart.demo.microbenchmarks.ThroughputLatencyClient {client_id} {clients_per_node} 2000 0 0 false false {sign_arg} --duration 60 --warmup 30 > client_{i}.log 2>&1'"
        p = subprocess.Popen(cmd, shell=True)
        processes.append(p)
    
    # Stable measurement window (client JVM start + staggered launch ~ a few seconds)
    launch_delay = 2 + 0.01 * clients_per_node
    window = (launch_time + launch_delay + WARMUP_SEC, launch_time + launch_delay + DURATION_SEC)

    # Wait for all client processes to finish with a timeout
    print("Waiting up to 120 seconds for clients to finish their 90-second benchmark (60s execution + 30s warmup)...")
    start_time = time.time()
    for p in processes:
        while p.poll() is None:
            elapsed = int(time.time() - start_time)
            if elapsed > 120:
                print("\n[ERROR] Clients have been running for over 120 seconds! They might be stuck (e.g. unable to connect to replicas).")
                print("Killing stuck client processes...")
                for proc in processes:
                    proc.kill()
                return window
            if elapsed % 10 == 0:
                print(f"... clients running for {elapsed} seconds ...")
            time.sleep(1)
    return window

def parse_throughput():
    print("Fetching aggregate throughput from Leader (Replica 0)...")
    cmd = f"ssh -A -o StrictHostKeyChecking=no {os.environ.get('USER')}@{REPLICA_NODES[0]} 'tail -n 100 {DIST_DIR}/server_0.log'"
    res = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    
    matches = re.findall(r"Throughput = ([\d\.]+) operations/sec", res.stdout)
    if matches:
        # Convert to floats and remove warmup/cooldown phases (first 20% and last 20%)
        values = [float(m) for m in matches]
        trim_len = len(values) // 5
        if trim_len > 0:
            values = values[trim_len:-trim_len]
        
        avg_throughput = sum(values) / len(values) if values else 0
        peak_throughput = max(values) if values else 0
        print("\n========================================================")
        print(f" FINAL AVERAGE THROUGHPUT: {avg_throughput:.2f} ops/sec")
        print(f" FINAL PEAK THROUGHPUT: {peak_throughput:.2f} ops/sec")
        print("========================================================\n")
        return avg_throughput, peak_throughput, res.stdout
    else:
        print("Could not find throughput in server logs. Did the benchmark finish?")
        return None, None, res.stdout

def parse_client_metrics():
    """Client-side throughput (sum over nodes) and latency percentiles in ms.
    Each client node records the latency of its first client (latencies_<id>.txt, ns)."""
    total_tput = 0.0
    tput_found = False
    lats = []
    for i in range(len(CLIENT_NODES)):
        log_path = f"{DIST_DIR}/client_{i}.log"
        m = []
        log_text = ""
        if os.path.exists(log_path):
            with open(log_path) as f:
                log_text = f.read()
            m = re.findall(r"^Throughput: ([\d\.]+) ops/sec", log_text, re.MULTILINE)
        if m:
            total_tput += float(m[-1])
            tput_found = True
        else:
            print(f"[WARN] client node {i} ({CLIENT_NODES[i]}) reported no throughput. Last log lines:")
            print("    " + "\n    ".join(log_text.strip().splitlines()[-15:]) if log_text else "    (client log missing)")
        lat_path = f"{DIST_DIR}/latencies_{client_base_id(i)}.txt"
        if os.path.exists(lat_path):
            with open(lat_path) as f:
                for line in f:
                    parts = line.split("\t")
                    if len(parts) >= 3:
                        lats.append(int(parts[2]) / 1e6)
    lat = None
    if lats:
        lats.sort()
        pct = lambda p: lats[min(len(lats) - 1, int(p * len(lats)))]
        lat = {"avg": sum(lats) / len(lats), "p50": pct(0.50), "p90": pct(0.90), "p99": pct(0.99)}
        print(f" CLIENT LATENCY (ms): avg={lat['avg']:.2f} p50={lat['p50']:.2f} p90={lat['p90']:.2f} p99={lat['p99']:.2f}  (samples={len(lats)})")
    if tput_found:
        print(f" CLIENT-SIDE THROUGHPUT: {total_tput:.2f} ops/sec")
    return (total_tput if tput_found else None), lat

def save_results(mode, algo, clients, num_replicas, avg, peak, client_tput, lat, log_text, res=None):
    results_dir = os.path.join(REMOTE_DIR, "cloudlab", "results")
    logs_dir = os.path.join(results_dir, "logs")
    os.makedirs(logs_dir, exist_ok=True)
    ts = time.strftime("%Y%m%d-%H%M%S")
    csv_path = os.path.join(results_dir, "latency_throughput.csv")
    if os.path.exists(csv_path):
        with open(csv_path) as f:
            header = f.readline()
        if "cluster_size" not in header and "leader_cpu_pct" in header:
            # Upgrade existing CSV to include cluster_size column
            pass
    new_file = not os.path.exists(csv_path)
    fmt = lambda v: f"{v:.2f}" if v is not None else "FAILED"
    res = res or {}
    reps = [res[n] for n in NODE_NAMES if n.startswith("replica") and n in res]
    clis = [res[n] for n in NODE_NAMES if n.startswith("client") and n in res]
    mean = lambda xs: sum(xs) / len(xs) if xs else None
    leader = res.get("replica0", {})
    res_cols = [leader.get("cpu"), mean([r["cpu"] for r in reps]), max([r["cpu"] for r in reps], default=None),
                mean([c["cpu"] for c in clis]), leader.get("tx"), leader.get("rx"),
                mean([r["tx"] for r in reps]), mean([r["rx"] for r in reps])]
    with open(csv_path, "a") as f:
        if new_file:
            f.write("timestamp,cluster_size,mode,algorithm,clients,server_avg_ops_sec,server_peak_ops_sec,"
                    "client_ops_sec,lat_avg_ms,lat_p50_ms,lat_p90_ms,lat_p99_ms,"
                    "leader_cpu_pct,replicas_cpu_avg_pct,replicas_cpu_max_pct,clients_cpu_avg_pct,"
                    "leader_tx_MBps,leader_rx_MBps,replicas_tx_avg_MBps,replicas_rx_avg_MBps\n")
        l = lat or {}
        f.write(f"{ts},{num_replicas},{mode},{algo},{clients},{fmt(avg)},{fmt(peak)},{fmt(client_tput)},"
                f"{fmt(l.get('avg'))},{fmt(l.get('p50'))},{fmt(l.get('p90'))},{fmt(l.get('p99'))},"
                + ",".join(fmt(v) for v in res_cols) + "\n")
    with open(os.path.join(logs_dir, f"{ts}_N{num_replicas}_mode{mode}_{algo}_c{clients}_server0.log"), "w") as f:
        f.write(log_text or "")
    # archive raw per-second monitor samples
    mon_out = os.path.join(logs_dir, "monitor", f"{ts}_N{num_replicas}_mode{mode}_{algo}_c{clients}")
    os.makedirs(mon_out, exist_ok=True)
    for name in NODE_NAMES:
        src = f"{MON_DIR}/{name}.csv"
        if os.path.exists(src):
            with open(src) as fi, open(os.path.join(mon_out, f"{name}.csv"), "w") as fo:
                fo.write(fi.read())
    print(f"Saved result to {csv_path}")

def main():
    if len(sys.argv) < 3:
        print("Usage: python3 distributed_orchestrator.py [use_signatures_mode] [algorithm] [num_clients=1600] [num_replicas=4]")
        print("Modes: 0 (MACs), 1 (Full Sigs), 2 (Server Sigs Only)")
        print("Algorithms: RSA, ECDSA, Falcon-512, ML-DSA-44, etc.")
        sys.exit(1)
        
    mode = int(sys.argv[1])
    algo = sys.argv[2]
    clients = int(sys.argv[3]) if len(sys.argv) > 3 else 1600
    replicas = int(sys.argv[4]) if len(sys.argv) > 4 else 4
    
    set_cluster_size(replicas)
    kill_all()
    generate_config(mode, algo, replicas)
    start_monitors()
    start_replicas(mode)
    window = run_distributed_clients(clients, mode)
    stop_monitors()
    time.sleep(2)  # let monitor files flush over NFS
    avg, peak, log_text = parse_throughput()
    client_tput, lat = parse_client_metrics()
    res = summarize_monitors(window)
    save_results(mode, algo, clients, replicas, avg, peak, client_tput, lat, log_text, res)
    kill_all()
    if client_tput is None:
        sys.exit(2)

if __name__ == "__main__":
    main()

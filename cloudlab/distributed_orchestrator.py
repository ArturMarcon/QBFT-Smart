#!/usr/bin/env python3
import os
import sys
import subprocess
import time
import re

# CloudLab Node assignments
REPLICA_NODES = ["10.10.1.1", "10.10.1.2", "10.10.1.3", "10.10.1.4"] # node0 to node3
CLIENT_NODES = ["10.10.1.5", "10.10.1.6", "10.10.1.7", "10.10.1.8"]  # node4 to node7
REMOTE_DIR = "/proj/ddc-PG0/Marcon/QBFT-Smart"
DIST_DIR = f"{REMOTE_DIR}/build/install/QBFT-Smart"

def run_cmd(cmd):
    print(f"Running: {cmd}")
    subprocess.run(cmd, shell=True, check=True)

def kill_all():
    print("Killing lingering processes on all nodes...")
    all_nodes = REPLICA_NODES + CLIENT_NODES
    for ip in all_nodes:
        cmd = f"ssh -A -o StrictHostKeyChecking=no -o ConnectTimeout=5 {os.environ.get('USER')}@{ip} 'pkill -9 -f bftsmart || true; rm -f {DIST_DIR}/config/currentView'"
        subprocess.run(cmd, shell=True, stderr=subprocess.DEVNULL)
    print("Waiting 5 seconds for old TCP sockets to clear (TIME_WAIT)...")
    time.sleep(5)

def generate_config(use_signatures, algo):
    print(f"Configuring system for useSignatures={use_signatures}, algorithm={algo}...")
    # Update system.config locally before we sync it
    with open(f"{DIST_DIR}/config/system.config", "r") as f:
        content = f.read()
    
    content = re.sub(r"system\.communication\.useSignatures\s*=.*", f"system.communication.useSignatures = {use_signatures}", content)
    content = re.sub(r"system\.communication\.defaultkeys\s*=.*", "system.communication.defaultkeys = true", content)
    content = re.sub(r"system\.communication\.cryptoProfile\s*=.*", f"system.communication.cryptoProfile = {algo}", content)
    content = re.sub(r"system\.totalordermulticast\.maxbatchsize\s*=.*", "system.totalordermulticast.maxbatchsize = 2048", content)
    
    with open(f"{DIST_DIR}/config/system.config", "w") as f:
        f.write(content)

    print("Generating hosts.config...")
    hosts_lines = ["# Automatically generated", "# server id, address and port"]
    for i, ip in enumerate(REPLICA_NODES):
        hosts_lines.append(f"{i} {ip} 11000 11001")
    hosts_lines.append("1001 127.0.0.1 11100")
    hosts_lines.append("7001 127.0.0.1 11101\n")
    with open(f"{DIST_DIR}/config/hosts.config", "w") as f:
        f.write("\n".join(hosts_lines))

def start_replicas(use_signatures):
    print("Starting 4 Replicas...")
    sign_arg = "nosig" if use_signatures == 0 else "default"
    for i, ip in enumerate(REPLICA_NODES):
        cmd = f"ssh -f -A -o StrictHostKeyChecking=no {os.environ.get('USER')}@{ip} 'cd {DIST_DIR} && ulimit -n 65536 && nohup ./smartrun.sh bftsmart.demo.microbenchmarks.ThroughputLatencyServer {i} 500 128 1024 false {sign_arg} </dev/null > server_{i}.log 2>&1 &'"
        subprocess.Popen(cmd, shell=True)
    time.sleep(10) # wait for replicas to initialize

def run_distributed_clients(total_clients, use_signatures):
    print(f"Launching {total_clients} clients across 4 distributed nodes...")
    clients_per_node = total_clients // len(CLIENT_NODES)
    
    processes = []
    base_id = 7000
    sign_arg = "nosig" if use_signatures == 0 else "default"
    for i, ip in enumerate(CLIENT_NODES):
        client_id = base_id + (i * 100)
        # 120 second duration, 30 second warmup, 0 byte payload
        cmd = f"ssh -A -o StrictHostKeyChecking=no {os.environ.get('USER')}@{ip} 'cd {DIST_DIR} && ulimit -n 65536 && ./smartrun.sh bftsmart.demo.microbenchmarks.ThroughputLatencyClient {client_id} {clients_per_node} 2000 0 0 false false {sign_arg} --duration 60 --warmup 30 > client_{i}.log 2>&1'"
        p = subprocess.Popen(cmd, shell=True)
        processes.append(p)
    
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
                return
            if elapsed % 10 == 0:
                print(f"... clients running for {elapsed} seconds ...")
            time.sleep(1)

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

def save_results(mode, algo, avg, peak, log_text):
    results_dir = os.path.join(REMOTE_DIR, "cloudlab", "results")
    logs_dir = os.path.join(results_dir, "logs")
    os.makedirs(logs_dir, exist_ok=True)
    ts = time.strftime("%Y%m%d-%H%M%S")
    csv_path = os.path.join(results_dir, "distributed_results.csv")
    new_file = not os.path.exists(csv_path)
    with open(csv_path, "a") as f:
        if new_file:
            f.write("timestamp,mode,algorithm,avg_ops_sec,peak_ops_sec\n")
        avg_s = f"{avg:.2f}" if avg is not None else "FAILED"
        peak_s = f"{peak:.2f}" if peak is not None else "FAILED"
        f.write(f"{ts},{mode},{algo},{avg_s},{peak_s}\n")
    with open(os.path.join(logs_dir, f"{ts}_mode{mode}_{algo}_server0.log"), "w") as f:
        f.write(log_text or "")
    print(f"Saved result to {csv_path}")

def main():
    if len(sys.argv) < 3:
        print("Usage: python3 distributed_orchestrator.py [use_signatures_mode] [algorithm]")
        print("Modes: 0 (MACs), 1 (Full Sigs), 2 (Client Sigs Only)")
        print("Algorithms: RSA, ECDSA, Falcon-512, ML-DSA-44, etc.")
        sys.exit(1)
        
    mode = int(sys.argv[1])
    algo = sys.argv[2]
    
    kill_all()
    generate_config(mode, algo)
    start_replicas(mode)
    run_distributed_clients(1600, mode)
    avg, peak, log_text = parse_throughput()
    save_results(mode, algo, avg, peak, log_text)
    kill_all()

if __name__ == "__main__":
    main()

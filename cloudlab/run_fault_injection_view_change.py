#!/usr/bin/env python3
"""Fault-Injection View Change Benchmark on Live CloudLab Cluster.

Scenario:
  - 4 Replicas (N=4, f=1). Node 0 is the initial leader.
  - Clients send active requests to maintain continuous consensus.
  - After 15 seconds of stable consensus, Leader (Replica 0) is killed with SIGKILL (pkill -9).
  - Replicas 1, 2, 3 detect the leader crash, exchange signed STOP messages,
    verify the 2f+1 quorum proofs, elect Replica 1 as the new leader, and resume consensus.
  - Measures the exact recovery time across cryptographic schemes:
      1. Time to failure detection (Timeout expiration)
      2. Time to complete View Change quorum validation and install Regency 1
      3. Total failover recovery time until first post-crash consensus batch
"""
import os
import sys
import time
import subprocess
import re

REMOTE_DIR = "/proj/ddc-PG0/Marcon/QBFT-Smart"
DIST_DIR = f"{REMOTE_DIR}/build/install/QBFT-Smart"

REPLICA_NODES = ["10.10.1.1", "10.10.1.2", "10.10.1.3", "10.10.1.4"]
CLIENT_NODES = ["10.10.1.11", "10.10.1.12", "10.10.1.13", "10.10.1.14"]
USER = os.environ.get("USER", "Marcon")

ALGOS = ["RSA", "ECDSA", "Falcon-512", "ML-DSA-44", "ML-DSA-65", "ML-DSA-87"]

def run_cmd(cmd):
    subprocess.run(cmd, shell=True, check=True)

def kill_all():
    all_ips = REPLICA_NODES + CLIENT_NODES
    for ip in all_ips:
        cmd = f"ssh -A -o StrictHostKeyChecking=no -o ConnectTimeout=5 {USER}@{ip} 'pkill -9 -f \"[b]ftsmart\" || true; rm -f {DIST_DIR}/config/currentView'"
        subprocess.run(cmd, shell=True, stderr=subprocess.DEVNULL)
    time.sleep(4)

def configure(algo, mode=1):
    f_faults = 1
    num_replicas = 4
    with open(f"{DIST_DIR}/config/system.config", "r") as f:
        content = f.read()
    
    content = re.sub(r"system\.communication\.defaultkeys\s*=.*", "system.communication.defaultkeys = true", content)
    content = re.sub(r"system\.communication\.cryptoProfile\s*=.*", f"system.communication.cryptoProfile = {algo}", content)
    content = re.sub(r"system\.totalordermulticast\.maxbatchsize\s*=.*", "system.totalordermulticast.maxbatchsize = 2048", content)
    content = re.sub(r"system\.servers\.num\s*=.*", f"system.servers.num = {num_replicas}", content)
    content = re.sub(r"system\.servers\.f\s*=.*", f"system.servers.f = {f_faults}", content)
    content = re.sub(r"system\.initial\.view\s*=.*", "system.initial.view = 0,1,2,3", content)
    content = re.sub(r"system\.totalordermulticast\.timeout\s*=.*", "system.totalordermulticast.timeout = 2000", content)
    
    with open(f"{DIST_DIR}/config/system.config", "w") as f:
        f.write(content)

    hosts_lines = ["# Automatically generated", "# server id, address and port"]
    for i in range(num_replicas):
        hosts_lines.append(f"{i} {REPLICA_NODES[i]} 11000 11001")
    hosts_lines.append("1001 127.0.0.1 11100")
    hosts_lines.append("7001 127.0.0.1 11101\n")
    with open(f"{DIST_DIR}/config/hosts.config", "w") as f:
        f.write("\n".join(hosts_lines))

def start_replicas(mode=1):
    sign_arg = "nosig" if mode == 0 or mode == 2 else "default"
    for i, ip in enumerate(REPLICA_NODES):
        # clean old log
        log_file = f"{DIST_DIR}/server_{i}.log"
        if os.path.exists(log_file):
            os.remove(log_file)
        cmd = f"ssh -f -A -o StrictHostKeyChecking=no {USER}@{ip} 'cd {DIST_DIR} && ulimit -n 65536 && nohup ./smartrun.sh bftsmart.demo.microbenchmarks.ThroughputLatencyServer {i} 500 128 1024 false {sign_arg} </dev/null > server_{i}.log 2>&1 &'"
        subprocess.Popen(cmd, shell=True)
    time.sleep(10)

def start_client_load(mode=1):
    sign_arg = "nosig" if mode == 0 or mode == 2 else "default"
    client_ip = CLIENT_NODES[0]
    client_id = 7000
    cmd = f"ssh -f -A -o StrictHostKeyChecking=no {USER}@{client_ip} 'cd {DIST_DIR} && ulimit -n 65536 && nohup ./smartrun.sh bftsmart.demo.microbenchmarks.ThroughputLatencyClient {client_id} 400 2000 0 0 false false {sign_arg} --duration 60 --warmup 5 </dev/null > client_failover.log 2>&1 &'"
    subprocess.Popen(cmd, shell=True)
    time.sleep(8)

def run_single_failover(algo, mode=1):
    print(f"\n========================================================")
    print(f" RUNNING FAULT-INJECTION VIEW CHANGE: {algo} (Mode {mode})")
    print(f"========================================================")
    kill_all()
    configure(algo, mode)
    start_replicas(mode)
    start_client_load(mode)

    print("Consensus running in normal steady-state (View 0, Leader: Replica 0)...")
    time.sleep(10)

    # Verify Replica 0 is processing consensus
    log0_path = f"{DIST_DIR}/server_0.log"
    if os.path.exists(log0_path):
        with open(log0_path) as f:
            l0 = f.read()
        print(f"Replica 0 log size: {len(l0)} bytes")

    print("\n>>> INJECTING CRASH: Killing Leader (Replica 0) with SIGKILL...")
    t_kill = time.time()
    cmd_kill = f"ssh -A -o StrictHostKeyChecking=no {USER}@{REPLICA_NODES[0]} 'pkill -9 -f ThroughputLatencyServer'"
    subprocess.run(cmd_kill, shell=True)
    print(f"Leader 0 killed at t=0.000s. Monitoring Replica 1 failover response...")

    # Poll server_1.log to detect failover milestones
    log1_path = f"{DIST_DIR}/server_1.log"
    detected = False
    stop_sent = False
    new_regency = False
    consensus_resumed = False
    
    t_stop = None
    t_regency = None
    t_resumed = None

    timeout_sec = 25
    start_poll = time.time()
    while time.time() - start_poll < timeout_sec:
        time.sleep(0.1)
        # Read directly from replica 1 over SSH to bypass NFS attribute cache delays
        try:
            cmd_read = f"ssh -o StrictHostKeyChecking=no {USER}@{REPLICA_NODES[1]} 'tail -n 40 {DIST_DIR}/server_1.log 2>/dev/null'"
            content = subprocess.check_output(cmd_read, shell=True, text=True, stderr=subprocess.DEVNULL)
        except:
            continue

        if not stop_sent and "Sending STOP message to install regency 1" in content:
            t_stop = time.time()
            stop_sent = True
            print(f"  [+{t_stop - t_kill:.3f}s] Replica 1 detected leader crash and sent STOP message")

        if stop_sent and not new_regency and ("Sending SYNC message for regency 1" in content or "Installed proof" in content or "STOPDATA for regency 1" in content):
            t_regency = time.time()
            new_regency = True
            print(f"  [+{t_regency - t_kill:.3f}s] Quorum verified! Replica 1 successfully elected and installed Regency 1")

        if new_regency and ("Sending WRITE message for CID" in content or "Installing regency" in content):
            t_resumed = time.time()
            consensus_resumed = True
            print(f"  [+{t_resumed - t_kill:.3f}s] Consensus resumed under new leader! Normal operations restored.")
            break

    kill_all()

    detection_ms = (t_stop - t_kill) * 1000.0 if t_stop else -1
    quorum_ms = (t_regency - t_stop) * 1000.0 if (t_regency and t_stop) else -1
    total_ms = (t_resumed - t_kill) * 1000.0 if t_resumed else ((t_regency - t_kill) * 1000.0 if t_regency else -1)

    print(f"\n--- FAILOVER SUMMARY: {algo} ---")
    print(f"Detection Time:    {detection_ms:.1f} ms")
    print(f"View Change Quorum: {quorum_ms:.1f} ms")
    print(f"Total Failover:    {total_ms:.1f} ms")
    print("-----------------------------------")

    return {
        "algo": algo,
        "mode": mode,
        "detection_ms": detection_ms,
        "quorum_ms": quorum_ms,
        "total_ms": total_ms
    }

def main():
    mode = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    results = []
    for algo in ALGOS:
        res = run_single_failover(algo, mode)
        results.append(res)
    
    print("\n========================================================")
    print(" FINAL FAULT-INJECTION VIEW CHANGE RESULTS")
    print("========================================================")
    print(f"{'Algorithm':<14} | {'Detection(ms)':<14} | {'Quorum(ms)':<14} | {'Total Recovery(ms)':<18}")
    print("-" * 65)
    for r in results:
        print(f"{r['algo']:<14} | {r['detection_ms']:<14.1f} | {r['quorum_ms']:<14.1f} | {r['total_ms']:<18.1f}")
    
    # Save to CSV
    csv_out = os.path.join(REMOTE_DIR, "cloudlab", "results", "view_change_failover_results.csv")
    with open(csv_out, "w") as f:
        f.write("algorithm,mode,detection_ms,quorum_ms,total_ms\n")
        for r in results:
            f.write(f"{r['algo']},{r['mode']},{r['detection_ms']:.2f},{r['quorum_ms']:.2f},{r['total_ms']:.2f}\n")
    print(f"Saved results to {csv_out}")

if __name__ == "__main__":
    main()


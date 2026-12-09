#!/usr/bin/env python3
import glob
import os
import sys
import subprocess
import time
import re

# CloudLab Node assignments
# Up to 10 dedicated replicas (node0 to node9)
ALL_REPLICAS = [f"10.10.1.{i + 1}" for i in range(10)]
# 4 dedicated client load generators. The 9-node allocation (4 replicas + 4 clients +
# coordinator) uses 10.10.1.5-8; the old 14-node profile used 10.10.1.11-14.
# Override with CLIENT_NODES="ip1 ip2 ip3 ip4" (check the real IPs with getent hosts).
CLIENT_NODES = os.environ.get("CLIENT_NODES", "10.10.1.5 10.10.1.6 10.10.1.7 10.10.1.8").replace(",", " ").split()
REPLICA_NODES = ALL_REPLICAS[:4]
# Request timeout written into system.config on every run, so a value left behind by
# the C4 script (2000 ms) can never leak into a performance run.
REQUEST_TIMEOUT_MS = int(os.environ.get("REQUEST_TIMEOUT_MS", "15000"))
# KEY_CACHE=false reproduces the old key loading (file re-read per key request). Those
# runs go to latency_throughput_nocache.csv so they never mix with the main CSV.
KEY_CACHE = os.environ.get("KEY_CACHE", "true").strip().lower() != "false"
# REQUEST_SIZE pads every client request with that many bytes (default 0). It is used for a
# control run: Mode 0 requests as large as a PQC signature, with nothing signed or verified per
# request. Those runs go to latency_throughput_payload.csv, with the size in an extra column.
REQUEST_SIZE = int(os.environ.get("REQUEST_SIZE", "0"))
REMOTE_DIR = "/proj/ddc-PG0/Marcon/QBFT-Smart"
# DIST_DIR selects the build that runs, e.g. a Bouncy Castle 1.77 checkout for the control
# runs (DIST_DIR=/proj/ddc-PG0/Marcon/QBFT-Smart-bc177/build/install/QBFT-Smart). Results and
# monitors always stay in REMOTE_DIR.
DIST_DIR = os.environ.get("DIST_DIR", f"{REMOTE_DIR}/build/install/QBFT-Smart").rstrip("/")
CODE_DIR = os.path.normpath(os.path.join(DIST_DIR, "..", "..", ".."))

def bc_version():
    """Bouncy Castle version of the build in DIST_DIR, from its bcprov jar."""
    jars = glob.glob(f"{DIST_DIR}/lib/bcprov-jdk18on-*.jar")
    return os.path.basename(jars[0])[len("bcprov-jdk18on-"):-len(".jar")] if jars else "unknown"

BC_VERSION = bc_version()
# This campaign (Bouncy Castle 1.77 x 1.87) never writes to the thesis CSVs in cloudlab/results:
# each Bouncy Castle version gets its own CSV in cloudlab/results/bc_versions.
RESULTS_DIR = os.path.join(REMOTE_DIR, "cloudlab", "results", "bc_versions")

MONITOR_SCRIPT = f"{REMOTE_DIR}/cloudlab/monitor.py"
MON_DIR = f"{REMOTE_DIR}/cloudlab/results/monitor_tmp"
NODE_NAMES = [f"replica{i}" for i in range(len(REPLICA_NODES))] + [f"client{i}" for i in range(len(CLIENT_NODES))]
WARMUP_SEC = 30
DURATION_SEC = 60

def set_cluster_size(n):
    global REPLICA_NODES, NODE_NAMES
    REPLICA_NODES = ALL_REPLICAS[:n]
    NODE_NAMES = [f"replica{i}" for i in range(len(REPLICA_NODES))] + [f"client{i}" for i in range(len(CLIENT_NODES))]
    overlap = sorted(set(REPLICA_NODES) & set(CLIENT_NODES))
    if overlap:
        print(f"[ERROR] {overlap} would be both replica and client with N={n}. Set CLIENT_NODES to other nodes.")
        sys.exit(1)

def set_config(content, key, value):
    """Sets 'key = value' in a system.config text, appending the line if the key is absent."""
    pattern = re.compile(r"^" + re.escape(key) + r"[ \t]*=.*$", re.MULTILINE)
    line = f"{key} = {value}"
    if pattern.search(content):
        return pattern.sub(line, content)
    return content.rstrip("\n") + "\n" + line + "\n"

def code_version():
    """Short commit hash of the checkout that built DIST_DIR, plus '+dirty' if tracked code changed
    (results and Python bytecode, which is tracked in cloudlab/__pycache__, are ignored)."""
    try:
        head = subprocess.run(["git", "-C", CODE_DIR, "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True).stdout.strip()
        dirty = subprocess.run(["git", "-C", CODE_DIR, "status", "--porcelain", "--untracked-files=no",
                                "--", ".", ":(exclude)cloudlab/results", ":(exclude)cloudlab/__pycache__"],
                               capture_output=True, text=True).stdout.strip()
        return (head or "unknown") + ("+dirty" if dirty else "")
    except Exception:
        return "unknown"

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

# Mode 3 is Mode 1 without the application-level payload signature: clients still sign each
# request (A1) and the replicas verify it in parallel before ordering (V1), but there is no
# second signature checked in the delivery thread (V2). The replicas run with useSignatures=1.
def protocol_use_signatures(mode):
    return 1 if mode == 3 else mode

def payload_sign_arg(mode):
    # Only Mode 1 signs the payload ("default" in ThroughputLatencyServer/Client); 0, 2 and 3 use "nosig".
    return "default" if mode == 1 else "nosig"

def generate_config(use_signatures, algo, num_replicas=4):
    print(f"Configuring system for mode {use_signatures} (useSignatures={protocol_use_signatures(use_signatures)}, "
          f"payload {payload_sign_arg(use_signatures)}), algorithm={algo}, replicas={num_replicas}...")
    f_faults = (num_replicas - 1) // 3
    # Update system.config locally before we sync it
    with open(f"{DIST_DIR}/config/system.config", "r") as f:
        content = f.read()
    
    content = re.sub(r"system\.communication\.useSignatures\s*=.*", f"system.communication.useSignatures = {protocol_use_signatures(use_signatures)}", content)
    content = re.sub(r"system\.communication\.defaultkeys\s*=.*", "system.communication.defaultkeys = true", content)
    content = re.sub(r"system\.communication\.cryptoProfile\s*=.*", f"system.communication.cryptoProfile = {algo}", content)
    content = re.sub(r"system\.totalordermulticast\.maxbatchsize\s*=.*", "system.totalordermulticast.maxbatchsize = 2048", content)
    content = re.sub(r"system\.servers\.num\s*=.*", f"system.servers.num = {num_replicas}", content)
    content = re.sub(r"system\.servers\.f\s*=.*", f"system.servers.f = {f_faults}", content)
    initial_view = ",".join(str(i) for i in range(num_replicas))
    content = re.sub(r"system\.initial\.view\s*=.*", f"system.initial.view = {initial_view}", content)
    content = set_config(content, "system.totalordermulticast.timeout", REQUEST_TIMEOUT_MS)
    content = set_config(content, "system.communication.keyCache", "true" if KEY_CACHE else "false")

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
    sign_arg = payload_sign_arg(use_signatures)
    for i, ip in enumerate(REPLICA_NODES):
        cmd = f"ssh -f -A -o StrictHostKeyChecking=no {os.environ.get('USER')}@{ip} 'cd {DIST_DIR} && ulimit -n 65536 && nohup ./smartrun.sh bftsmart.demo.microbenchmarks.ThroughputLatencyServer {i} 500 128 1024 false {sign_arg} </dev/null > server_{i}.log 2>&1 &'"
        subprocess.Popen(cmd, shell=True)
    time.sleep(10 + len(REPLICA_NODES)) # wait for replicas to initialize

CLIENT_ID_BASE = 7000
CLIENT_ID_STRIDE = 1000  # IDs per client node; must exceed clients_per_node to avoid ID collisions

def client_base_id(i):
    return CLIENT_ID_BASE + i * CLIENT_ID_STRIDE

def run_distributed_clients(total_clients, use_signatures):
    print(f"Launching {total_clients} clients across {len(CLIENT_NODES)} client node(s)...")
    clients_per_node = max(1, total_clients // len(CLIENT_NODES))
    
    processes = []
    # Only in Mode 1 do clients sign the payload (default); in Modes 0, 2 and 3 they send nosig.
    # In Mode 3 the client proxy still signs each request (A1), because useSignatures=1.
    sign_arg = payload_sign_arg(use_signatures)
    launch_time = time.time()
    for i, ip in enumerate(CLIENT_NODES):
        client_id = client_base_id(i)
        # remove stale latency/log files (DIST_DIR is on the shared /proj NFS mount)
        for stale in (f"{DIST_DIR}/latencies_{client_id}.txt", f"{DIST_DIR}/client_{i}.log"):
            if os.path.exists(stale):
                os.remove(stale)
        # 60 second duration (incl. 30 second warmup), REQUEST_SIZE-byte payload (0 by default)
        cmd = f"ssh -A -o StrictHostKeyChecking=no {os.environ.get('USER')}@{ip} 'cd {DIST_DIR} && ulimit -n 65536 && ./smartrun.sh bftsmart.demo.microbenchmarks.ThroughputLatencyClient {client_id} {clients_per_node} 2000 {REQUEST_SIZE} 0 false false {sign_arg} --duration 60 --warmup 30 > client_{i}.log 2>&1'"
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

BATCHSTATS_RE = re.compile(r"BATCHSTATS t=(\d+) window_ms=(\d+) instances=(\d+) requests=(\d+) avg=\S+ max=(\d+)")

def fetch_batchstats(window):
    """Consensus batch sizes logged by the leader (TOMLayer.createPropose), one line per second.
    Prints the average over the stable window and returns the raw lines."""
    cmd = f"ssh -A -o StrictHostKeyChecking=no {os.environ.get('USER')}@{REPLICA_NODES[0]} 'grep -a -e BATCHSTATS -e \"First PROPOSE\" {DIST_DIR}/server_0.log'"
    text = subprocess.run(cmd, shell=True, capture_output=True, text=True).stdout
    t_lo, t_hi = window
    span = 0.0
    instances = requests = biggest = 0
    for m in BATCHSTATS_RE.finditer(text):
        if t_lo <= int(m.group(1)) / 1000.0 <= t_hi:
            span += int(m.group(2)) / 1000.0
            instances += int(m.group(3))
            requests += int(m.group(4))
            biggest = max(biggest, int(m.group(5)))
    if instances:
        print(f" CONSENSUS BATCH (leader, stable window): {instances / span:.1f} instances/s, "
              f"{requests / instances:.2f} requests/instance (max {biggest})")
    else:
        print("[WARN] no BATCHSTATS lines from the leader in the stable window")
    return text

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

def save_results(mode, algo, clients, num_replicas, avg, peak, client_tput, lat, log_text, res=None, batch_text=""):
    results_dir = RESULTS_DIR
    logs_dir = os.path.join(results_dir, "logs")
    os.makedirs(logs_dir, exist_ok=True)
    ts = time.strftime("%Y%m%d-%H%M%S")
    tag = f"_bc{BC_VERSION}" + ("" if KEY_CACHE else "_nocache") + (f"_req{REQUEST_SIZE}" if REQUEST_SIZE else "")
    csv_name = f"latency_throughput_bc{BC_VERSION}.csv" if KEY_CACHE else f"latency_throughput_bc{BC_VERSION}_nocache.csv"
    if REQUEST_SIZE:
        csv_name = csv_name.replace(".csv", "_payload.csv")
    csv_path = os.path.join(results_dir, csv_name)
    size_hdr = ",request_size_B" if REQUEST_SIZE else ""
    size_col = f",{REQUEST_SIZE}" if REQUEST_SIZE else ""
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
                    f"leader_tx_MBps,leader_rx_MBps,replicas_tx_avg_MBps,replicas_rx_avg_MBps{size_hdr}\n")
        l = lat or {}
        f.write(f"{ts},{num_replicas},{mode},{algo},{clients},{fmt(avg)},{fmt(peak)},{fmt(client_tput)},"
                f"{fmt(l.get('avg'))},{fmt(l.get('p50'))},{fmt(l.get('p90'))},{fmt(l.get('p99'))},"
                + ",".join(fmt(v) for v in res_cols) + size_col + "\n")
    run_name = f"{ts}_N{num_replicas}_mode{mode}_{algo}_c{clients}{tag}"
    with open(os.path.join(logs_dir, f"{run_name}_server0.log"), "w") as f:
        f.write(f"# code={code_version()} bc={BC_VERSION} dist={DIST_DIR} key_cache={str(KEY_CACHE).lower()} "
                f"request_timeout_ms={REQUEST_TIMEOUT_MS} request_size={REQUEST_SIZE} "
                f"clients_on={','.join(CLIENT_NODES)}\n")
        f.write(log_text or "")
    if batch_text:
        with open(os.path.join(logs_dir, f"{run_name}_batchstats.log"), "w") as f:
            f.write(batch_text)
    # archive raw per-second monitor samples
    mon_out = os.path.join(logs_dir, "monitor", run_name)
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
        print("Modes: 0 (MACs), 1 (Full Sigs), 2 (Server Sigs Only), 3 (Mode 1 without the payload signature)")
        print("Algorithms: RSA, ECDSA, Falcon-512, ML-DSA-44, etc.")
        sys.exit(1)
        
    mode = int(sys.argv[1])
    algo = sys.argv[2]
    clients = int(sys.argv[3]) if len(sys.argv) > 3 else 1600
    replicas = int(sys.argv[4]) if len(sys.argv) > 4 else 4
    
    set_cluster_size(replicas)
    if BC_VERSION == "unknown":
        print(f"[ERROR] no bcprov jar in {DIST_DIR}/lib. Run ./gradlew installDist in {CODE_DIR}.")
        sys.exit(1)
    print(f"Code {code_version()} | Bouncy Castle {BC_VERSION} | dist {DIST_DIR}")
    print(f"Key cache {'on' if KEY_CACHE else 'OFF'} | request timeout {REQUEST_TIMEOUT_MS} ms "
          f"| request payload {REQUEST_SIZE} B "
          f"| replicas {REPLICA_NODES} | clients {CLIENT_NODES}")
    kill_all()
    generate_config(mode, algo, replicas)
    start_monitors()
    start_replicas(mode)
    window = run_distributed_clients(clients, mode)
    stop_monitors()
    time.sleep(2)  # let monitor files flush over NFS
    avg, peak, log_text = parse_throughput()
    client_tput, lat = parse_client_metrics()
    batch_text = fetch_batchstats(window)
    res = summarize_monitors(window)
    save_results(mode, algo, clients, replicas, avg, peak, client_tput, lat, log_text, res, batch_text)
    kill_all()
    if client_tput is None:
        sys.exit(2)

if __name__ == "__main__":
    main()

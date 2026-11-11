#!/usr/bin/env python3
"""C4: leader crash and leader change on the live CloudLab cluster (revised 2026-11-11).

Scenario:
  - 4 replicas (N=4, f=1); replica 0 is the initial leader.
  - One client node keeps 400 clients sending requests, so consensus never idles.
  - After a steady-state period the leader is killed with SIGKILL and replica 1
    takes over (regency 1).

Measurement (no NFS polling):
  - The kill instant is taken on the leader node itself (`date +%s.%N` right before
    pkill), and every milestone comes from the replicas' own timestamped log lines
    (config/logback.xml). The logs are fetched over SSH after the run. Clocks are
    NTP-synchronized.
  - All columns are milliseconds after the kill:
      first_timeout_ms  replica 1: first expiry of the request timer. It only forwards
                        the pending requests to the leader.
      stop_rX_ms        replica X sends STOP for regency 1 (second expiry).
                        Detection = stop_r1_ms.
      sync_ms           replica 1 (new leader) sends SYNC: the STOP quorum and the
                        STOPDATA messages (signed CollectData) have been processed.
      write_ms          replica 1 resumes the pending consensus (WRITE after SYNC).
      first_propose_ms  replica 1 proposes its first new batch as leader.
                        Total failover = first_propose_ms.
  - With request timeout T, the protocol predicts the STOP between 2T and 3T.
  - pre_kill_timeouts counts timer expiries before the kill. It should be 0;
    otherwise the run is suspect.

Usage:  python3 cloudlab/run_fault_injection_view_change.py [mode=1]
Env:    ALGOS="RSA ECDSA ..."  REPS=3  C4_TIMEOUT_MS=2000  C4_CLIENTS=400
        CLIENT_NODES="10.10.1.5 10.10.1.6 10.10.1.7 10.10.1.8"  REQUEST_TIMEOUT_MS=15000
The request timeout in system.config is set back to REQUEST_TIMEOUT_MS at the end, even on errors.
Results: cloudlab/results/view_change_c4_timestamped.csv (appended after every run) and
         cloudlab/results/logs/view_change/<run>/ (replica logs, timestamped lines only).
"""
import os
import re
import sys
import time
import subprocess
from datetime import datetime

REMOTE_DIR = "/proj/ddc-PG0/Marcon/QBFT-Smart"
DIST_DIR = f"{REMOTE_DIR}/build/install/QBFT-Smart"
CONFIG_PATH = f"{DIST_DIR}/config/system.config"
RESULTS_DIR = os.path.join(REMOTE_DIR, "cloudlab", "results")
CSV_OUT = os.path.join(RESULTS_DIR, "view_change_c4_timestamped.csv")
LOGS_OUT = os.path.join(RESULTS_DIR, "logs", "view_change")

REPLICA_NODES = ["10.10.1.1", "10.10.1.2", "10.10.1.3", "10.10.1.4"]
CLIENT_NODES = os.environ.get("CLIENT_NODES", "10.10.1.5 10.10.1.6 10.10.1.7 10.10.1.8").replace(",", " ").split()
USER = os.environ.get("USER", "Marcon")

ALGOS = os.environ.get("ALGOS", "RSA ECDSA Falcon-512 ML-DSA-44 ML-DSA-65 ML-DSA-87").split()
REPS = int(os.environ.get("REPS", "3"))
C4_TIMEOUT_MS = int(os.environ.get("C4_TIMEOUT_MS", "2000"))
REQUEST_TIMEOUT_MS = int(os.environ.get("REQUEST_TIMEOUT_MS", "15000"))
NUM_CLIENTS = int(os.environ.get("C4_CLIENTS", "400"))
STEADY_SEC = 10        # steady state before the crash (after the client start-up wait)
WAIT_RECOVERY_SEC = 30  # give up waiting for the new leader after this long
MAX_LOG_LINE = 300     # long lines (e.g. lists of timed-out requests) are cut in the saved logs

SSH_OPTS = ["-A", "-o", "StrictHostKeyChecking=no", "-o", "ConnectTimeout=5"]

# Log markers (bftsmart.tom.core.Synchronizer, RequestsTimer and TOMLayer)
M_TIMEOUT = "The following requests timed out"
M_STOP = "Sending STOP message to install regency 1 "
M_SYNC = "Sending SYNC message for regency 1"
M_WRITE = "Sending WRITE message for CID"
M_PROPOSE = "First PROPOSE by this replica"

TS_LINE = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d{3}[+-]\d{4}) -- (.*)$")

CSV_COLUMNS = ["timestamp", "algorithm", "mode", "rep", "timeout_ms", "code", "pre_kill_timeouts",
               "first_timeout_ms", "stop_r1_ms", "stop_r2_ms", "stop_r3_ms", "sync_ms", "write_ms",
               "first_propose_ms"]


def ssh(ip, remote_cmd, **kw):
    """Runs remote_cmd on ip. The command is one argument, so only the remote shell parses it."""
    return subprocess.run(["ssh", *SSH_OPTS, f"{USER}@{ip}", remote_cmd], **kw)


def ssh_output(ip, remote_cmd):
    res = ssh(ip, remote_cmd, capture_output=True)
    return res.stdout.decode("utf-8", errors="replace")


def ssh_background(ip, remote_cmd):
    subprocess.Popen(["ssh", "-f", *SSH_OPTS, f"{USER}@{ip}", remote_cmd])


def set_config(content, key, value):
    """Sets 'key = value' in a system.config text, appending the line if the key is absent."""
    pattern = re.compile(r"^" + re.escape(key) + r"[ \t]*=.*$", re.MULTILINE)
    line = f"{key} = {value}"
    if pattern.search(content):
        return pattern.sub(line, content)
    return content.rstrip("\n") + "\n" + line + "\n"


def code_version():
    try:
        head = subprocess.run(["git", "-C", REMOTE_DIR, "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True).stdout.strip()
        dirty = subprocess.run(["git", "-C", REMOTE_DIR, "status", "--porcelain", "--untracked-files=no",
                                "--", ".", ":(exclude)cloudlab/results", ":(exclude)cloudlab/__pycache__"],
                               capture_output=True, text=True).stdout.strip()
        return (head or "unknown") + ("+dirty" if dirty else "")
    except Exception:
        return "unknown"


def kill_all():
    for ip in REPLICA_NODES + CLIENT_NODES:
        ssh(ip, f'pkill -9 -f "[b]ftsmart" || true; rm -f {DIST_DIR}/config/currentView',
            stderr=subprocess.DEVNULL)
    time.sleep(4)


def configure(algo, mode):
    with open(CONFIG_PATH) as f:
        content = f.read()
    settings = [
        # The old script never set useSignatures, so C4 ran with whatever mode the last sweep left behind
        ("system.communication.useSignatures", mode),
        ("system.communication.defaultkeys", "true"),
        ("system.communication.cryptoProfile", algo),
        ("system.communication.keyCache", "true"),
        ("system.totalordermulticast.maxbatchsize", 2048),
        ("system.servers.num", 4),
        ("system.servers.f", 1),
        ("system.initial.view", "0,1,2,3"),
        ("system.totalordermulticast.timeout", C4_TIMEOUT_MS),
    ]
    for key, value in settings:
        content = set_config(content, key, value)
    with open(CONFIG_PATH, "w") as f:
        f.write(content)

    hosts_lines = ["# Automatically generated", "# server id, address and port"]
    for i, ip in enumerate(REPLICA_NODES):
        hosts_lines.append(f"{i} {ip} 11000 11001")
    hosts_lines.append("1001 127.0.0.1 11100")
    hosts_lines.append("7001 127.0.0.1 11101\n")
    with open(f"{DIST_DIR}/config/hosts.config", "w") as f:
        f.write("\n".join(hosts_lines))


def restore_timeout():
    with open(CONFIG_PATH) as f:
        content = f.read()
    with open(CONFIG_PATH, "w") as f:
        f.write(set_config(content, "system.totalordermulticast.timeout", REQUEST_TIMEOUT_MS))
    print(f"Restored system.totalordermulticast.timeout = {REQUEST_TIMEOUT_MS} in {CONFIG_PATH}")


def sign_arg(mode):
    return "nosig" if mode in (0, 2) else "default"


def start_replicas(mode):
    for i, ip in enumerate(REPLICA_NODES):
        log_file = f"{DIST_DIR}/server_{i}.log"
        if os.path.exists(log_file):
            os.remove(log_file)
        ssh_background(ip, f"cd {DIST_DIR} && ulimit -n 65536 && nohup ./smartrun.sh "
                           f"bftsmart.demo.microbenchmarks.ThroughputLatencyServer {i} 500 128 1024 false "
                           f"{sign_arg(mode)} </dev/null > server_{i}.log 2>&1 &")
    time.sleep(10)


def start_client_load(mode):
    ssh_background(CLIENT_NODES[0], f"cd {DIST_DIR} && ulimit -n 65536 && nohup ./smartrun.sh "
                                    f"bftsmart.demo.microbenchmarks.ThroughputLatencyClient 7000 {NUM_CLIENTS} "
                                    f"2000 0 0 false false {sign_arg(mode)} --duration 60 --warmup 5 "
                                    f"</dev/null > client_failover.log 2>&1 &")
    time.sleep(8)


def parse_events(log_text):
    """[(epoch seconds, message)] for every timestamped log line."""
    events = []
    for line in log_text.splitlines():
        m = TS_LINE.match(line)
        if m:
            t = datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S.%f%z").timestamp()
            events.append((t, m.group(2)))
    return events


def ms_after(events, t_kill, marker):
    """Milliseconds from the kill to the first line after it that contains marker, or None."""
    for t, msg in events:
        if t >= t_kill and marker in msg:
            return (t - t_kill) * 1000.0
    return None


def wait_for_new_leader():
    deadline = time.time() + WAIT_RECOVERY_SEC
    while time.time() < deadline:
        out = ssh_output(REPLICA_NODES[1], f"grep -c -a '{M_PROPOSE}' {DIST_DIR}/server_1.log").strip()
        if out.isdigit() and int(out) > 0:
            return True
        time.sleep(1)
    return False


def save_logs(run_dir, logs, kill_out):
    os.makedirs(run_dir, exist_ok=True)
    for i, text in logs.items():
        with open(os.path.join(run_dir, f"server_{i}.log"), "w") as f:
            for line in text.splitlines():
                if TS_LINE.match(line):
                    f.write((line[:MAX_LOG_LINE] + " [...]" if len(line) > MAX_LOG_LINE else line) + "\n")
    with open(os.path.join(run_dir, "kill.txt"), "w") as f:
        f.write(kill_out)


def append_csv(row):
    new_file = not os.path.exists(CSV_OUT)
    fmt = lambda v: "" if v is None else (f"{v:.1f}" if isinstance(v, float) else str(v))
    with open(CSV_OUT, "a") as f:
        if new_file:
            f.write(",".join(CSV_COLUMNS) + "\n")
        f.write(",".join(fmt(row.get(c)) for c in CSV_COLUMNS) + "\n")


def run_single_failover(algo, mode=1, rep=1):
    print("\n========================================================")
    print(f" FAULT-INJECTION VIEW CHANGE: {algo} (mode {mode}, rep {rep}, timeout {C4_TIMEOUT_MS} ms)")
    print("========================================================")
    ts = time.strftime("%Y%m%d-%H%M%S")
    kill_all()
    configure(algo, mode)
    start_replicas(mode)
    start_client_load(mode)
    print("Steady state (view 0, leader = replica 0)...")
    time.sleep(STEADY_SEC)

    print(">>> Killing the leader (replica 0) with SIGKILL")
    kill_out = ssh_output(REPLICA_NODES[0], "date +%s.%N; pkill -9 -f '[T]hroughputLatencyServer'; echo pkill_exit=$?")
    try:
        t_kill = float(kill_out.split()[0])
    except (IndexError, ValueError):
        t_kill = time.time()
        print(f"[WARN] no timestamp from the leader node ({kill_out.strip()!r}); using the coordinator clock")
        kill_out += f"\ncoordinator_time={t_kill}\n"

    recovered = wait_for_new_leader()
    if not recovered:
        print(f"[WARN] replica 1 did not propose as leader within {WAIT_RECOVERY_SEC} s")
    time.sleep(2)  # let replicas 2 and 3 log their own milestones
    logs = {i: ssh_output(REPLICA_NODES[i], f"cat {DIST_DIR}/server_{i}.log") for i in (1, 2, 3)}
    kill_all()

    events = {i: parse_events(text) for i, text in logs.items()}
    save_logs(os.path.join(LOGS_OUT, f"{ts}_{algo}_mode{mode}_rep{rep}"), logs, kill_out)

    r1 = events[1]
    row = {
        "timestamp": ts, "algorithm": algo, "mode": mode, "rep": rep, "timeout_ms": C4_TIMEOUT_MS,
        "code": code_version(),
        "pre_kill_timeouts": sum(1 for t, msg in r1 if t < t_kill and M_TIMEOUT in msg),
        "first_timeout_ms": ms_after(r1, t_kill, M_TIMEOUT),
        "stop_r1_ms": ms_after(r1, t_kill, M_STOP),
        "stop_r2_ms": ms_after(events[2], t_kill, M_STOP),
        "stop_r3_ms": ms_after(events[3], t_kill, M_STOP),
        "sync_ms": ms_after(r1, t_kill, M_SYNC),
        "write_ms": ms_after(r1, t_kill, M_WRITE),
        "first_propose_ms": ms_after(r1, t_kill, M_PROPOSE),
    }
    append_csv(row)

    show = lambda v: "n/a" if v is None else f"{v:.1f} ms"
    vc = row["sync_ms"] - row["stop_r1_ms"] if row["sync_ms"] is not None and row["stop_r1_ms"] is not None else None
    print(f"--- {algo} rep {rep}: first timeout {show(row['first_timeout_ms'])} | detection (STOP) "
          f"{show(row['stop_r1_ms'])} | STOP->SYNC {show(vc)} | total (first propose) "
          f"{show(row['first_propose_ms'])} | timeouts before kill: {row['pre_kill_timeouts']}")
    if not events[1]:
        print("[WARN] replica 1 log has no timestamped lines: is config/logback.xml the new one (installDist)?")

    # Keys kept for older callers (run_rsa_failover.py)
    row["detection_ms"] = row["stop_r1_ms"] if row["stop_r1_ms"] is not None else -1
    row["quorum_ms"] = vc if vc is not None else -1
    row["total_ms"] = row["first_propose_ms"] if row["first_propose_ms"] is not None else -1
    return row


def median(values):
    v = sorted(x for x in values if x is not None)
    if not v:
        return None
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def main():
    mode = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    overlap = sorted(set(REPLICA_NODES) & set(CLIENT_NODES))
    if overlap:
        sys.exit(f"[ERROR] {overlap} are both replica and client nodes; set CLIENT_NODES")
    print(f"C4: algos={ALGOS} reps={REPS} mode={mode} timeout={C4_TIMEOUT_MS} ms clients={NUM_CLIENTS} "
          f"on {CLIENT_NODES[0]} | code {code_version()}")
    print(f"Expected detection with T={C4_TIMEOUT_MS} ms: {2 * C4_TIMEOUT_MS}-{3 * C4_TIMEOUT_MS} ms after the crash")

    results = []
    try:
        for rep in range(1, REPS + 1):  # repetition loop outermost: drift is spread over all schemes
            for algo in ALGOS:
                results.append(run_single_failover(algo, mode, rep))
    finally:
        kill_all()
        restore_timeout()

    print("\n========================================================")
    print(f" C4 SUMMARY (median of {REPS} repetitions, ms after the crash)")
    print("========================================================")
    print(f"{'Algorithm':<12} | {'1st timeout':>11} | {'STOP (det.)':>11} | {'SYNC':>9} | {'1st propose':>11}")
    print("-" * 66)
    show = lambda v: "n/a" if v is None else f"{v:.0f}"
    for algo in ALGOS:
        rows = [r for r in results if r["algorithm"] == algo]
        print(f"{algo:<12} | {show(median(r['first_timeout_ms'] for r in rows)):>11} | "
              f"{show(median(r['stop_r1_ms'] for r in rows)):>11} | {show(median(r['sync_ms'] for r in rows)):>9} | "
              f"{show(median(r['first_propose_ms'] for r in rows)):>11}")
    print(f"Saved to {CSV_OUT} and {LOGS_OUT}/")


if __name__ == "__main__":
    main()

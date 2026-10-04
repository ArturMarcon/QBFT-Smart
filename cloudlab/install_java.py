import os
import subprocess

ips = ["10.10.1.1", "10.10.1.2", "10.10.1.3", "10.10.1.4"]
procs = []

for ip in ips:
    cmd = f"ssh -o StrictHostKeyChecking=no Marcon@{ip} 'sudo apt-get update && sudo DEBIAN_FRONTEND=noninteractive apt-get install -y openjdk-17-jre-headless dos2unix tmux python3'"
    p = subprocess.Popen(cmd, shell=True)
    procs.append(p)

for p in procs:
    p.wait()

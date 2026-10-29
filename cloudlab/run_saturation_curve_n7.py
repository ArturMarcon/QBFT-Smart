#!/usr/bin/env python3
"""Run saturation curve (knee) for N=7 in Mode 1 (Zero-Trust).
Sweeps clients: 100, 400, 800, 1200 (1600 is already recorded).
Algorithms: RSA, ECDSA, Falcon-512, ML-DSA-44.
"""
import subprocess
import sys
import time

ALGOS = ["RSA", "ECDSA", "Falcon-512", "ML-DSA-44"]
CLIENT_COUNTS = [100, 400, 800, 1200]
MODE = 1
REPLICAS = 7

print("===================================================================")
print(f" STARTING SATURATION SWEEP: N={REPLICAS}, Mode={MODE}")
print(f" Algorithms: {ALGOS}")
print(f" Clients:    {CLIENT_COUNTS}")
print("===================================================================")

total = len(ALGOS) * len(CLIENT_COUNTS)
idx = 0

for algo in ALGOS:
    for clients in CLIENT_COUNTS:
        idx += 1
        print(f"\n>>> [{idx}/{total}] Running {algo} with {clients} clients (N={REPLICAS}, Mode={MODE})...")
        cmd = f"python3 cloudlab/distributed_orchestrator.py {MODE} {algo} {clients} {REPLICAS}"
        subprocess.run(cmd, shell=True)
        time.sleep(3)

print("\n===================================================================")
print(" SATURATION SWEEP COMPLETED SUCCESSFULLY!")
print("===================================================================")


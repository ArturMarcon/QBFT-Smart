# LEGACY (2026-10): one-off patch of the RSA row in the OLD view_change_failover_results.csv.
# Do not use for the rerun: run_fault_injection_view_change.py now measures differently
# (timestamped logs) and writes view_change_c4_timestamped.csv; mixing both would be wrong.
import sys
import os
sys.path.append("/proj/ddc-PG0/Marcon/QBFT-Smart")
from cloudlab.run_fault_injection_view_change import run_single_failover

res = run_single_failover("RSA", 1)
print("RSA RESULT:", res)

csv_path = "/proj/ddc-PG0/Marcon/QBFT-Smart/cloudlab/results/view_change_failover_results.csv"
if os.path.exists(csv_path):
    with open(csv_path, "r") as f:
        lines = f.readlines()
    new_lines = []
    for l in lines:
        if l.startswith("RSA,"):
            new_lines.append(f"RSA,1,{res['detection_ms']:.2f},{res['quorum_ms']:.2f},{res['total_ms']:.2f}\n")
        else:
            new_lines.append(l)
    with open(csv_path, "w") as f:
        f.writelines(new_lines)
print("Updated RSA in CSV")

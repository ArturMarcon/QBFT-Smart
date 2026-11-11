#!/usr/bin/env bash
# Sweep of Cluster Scalability (N=4, 7, 10) across 3 Modes and 7 Algorithms.
# Option B: Saturated Load (1600 clients). Run inside tmux.
#
#   Modes:
#     0: Baseline (MACs on normal path, PQC only on View Change)
#     1: Zero-Trust (Every client request signed, full signatures in flight)
#     2: Server Capacity (Replicas verify signatures, no client bottleneck)
#
#   Cluster Sizes:
#     N=4  (f=1, quorum=3)
#     N=7  (f=2, quorum=5)
#     N=10 (f=3, quorum=7)

cd "$(dirname "$0")/.." || exit 1

# The GitHub repo is private: without credentials git must fail at once instead of
# waiting for a password on the terminal (which would freeze the sweep inside tmux).
export GIT_TERMINAL_PROMPT=0
export GIT_SSH_COMMAND="ssh -o BatchMode=yes"

CLUSTER_SIZES=${CLUSTER_SIZES:-"4 7 10"}
MODES=${MODES:-"0 1 2"}
ALGOS=${ALGOS:-"RSA ECDSA Falcon-512 Falcon-1024 ML-DSA-44 ML-DSA-65 ML-DSA-87"}
CLIENTS=${CLIENTS:-"1600"}
REPS=${REPS:-1}

mkdir -p cloudlab/results
LOG="cloudlab/results/sweep_cluster_scale_$(date +%Y%m%d-%H%M%S).log"

# Commit + push results so nothing is lost if the CloudLab experiment expires.
push_results() {
  git add cloudlab/results/ >/dev/null 2>&1
  if git commit -q -m "Auto-save cluster sweep: $1" >/dev/null 2>&1; then
    git pull -q --rebase >/dev/null 2>&1
    if git push -q >/dev/null 2>&1; then
      echo "[git] pushed results ($1)" | tee -a "$LOG"
    else
      echo "[git] committed locally ($1)" | tee -a "$LOG"
    fi
  fi
}

total=$(( $(wc -w <<< "$CLUSTER_SIZES") * $(wc -w <<< "$MODES") * $(wc -w <<< "$ALGOS") * $(wc -w <<< "$CLIENTS") * REPS ))
n_run=0
echo "=== CLUSTER SCALE SWEEP (Option B) ===" | tee -a "$LOG"
echo "Cluster sizes: [$CLUSTER_SIZES]" | tee -a "$LOG"
echo "Modes:         [$MODES]" | tee -a "$LOG"
echo "Algorithms:    [$ALGOS]" | tee -a "$LOG"
echo "Clients:       [$CLIENTS]" | tee -a "$LOG"
echo "Total runs:    $total (~$((total * 2)) minutes)" | tee -a "$LOG"
echo "======================================" | tee -a "$LOG"

for rep in $(seq 1 "$REPS"); do
  for n in $CLUSTER_SIZES; do
    for mode in $MODES; do
      for algo in $ALGOS; do
        for c in $CLIENTS; do
          n_run=$((n_run + 1))
          echo "=== [$n_run/$total] $(date '+%F %T') N=$n mode=$mode algo=$algo clients=$c rep=$rep ===" | tee -a "$LOG"
          python3 cloudlab/distributed_orchestrator.py "$mode" "$algo" "$c" "$n" 2>&1 | tee -a "$LOG" || true
        done
        push_results "N=$n mode=$mode algo=$algo"
      done
    done
  done
done

echo "=== Sweep finished $(date '+%F %T') ===" | tee -a "$LOG"
push_results "final cluster scale sweep"

#!/usr/bin/env bash
# Unattended latency/throughput sweep of the two scenarios. Run inside tmux.
#   Scenario A "PQC on view change": useSignatures=0 (MACs on the normal path,
#              replicas sign ACCEPT proofs used by view change)
#   Scenario B "Zero trust":         useSignatures=1 (every client request signed too)
#
# For each (mode, algorithm) the number of clients is scaled to build the
# latency x throughput curve. Results: cloudlab/results/bc_versions/latency_throughput_bc<version>.csv
# (DIST_DIR selects the build, see distributed_orchestrator.py)
#
# Override with env vars, e.g.:
#   ALGOS="ML-DSA-44 Falcon-512" MODES="1" CLIENTS="40 400 1600" REPS=2 ./cloudlab/run_scenarios.sh

cd "$(dirname "$0")/.." || exit 1

# The GitHub repo is private: without credentials git must fail at once instead of
# waiting for a password on the terminal (which would freeze the sweep inside tmux).
export GIT_TERMINAL_PROMPT=0
export GIT_SSH_COMMAND="ssh -o BatchMode=yes"

ALGOS=${ALGOS:-"RSA ECDSA Falcon-512 Falcon-1024 ML-DSA-44 ML-DSA-65 ML-DSA-87"}
MODES=${MODES:-"2"}
CLIENTS=${CLIENTS:-"4 20 40 100 200 400 800 1200 1600"}   # total clients, split over 4 client nodes
REPS=${REPS:-1}

mkdir -p cloudlab/results
LOG="cloudlab/results/sweep_$(date +%Y%m%d-%H%M%S).log"

# Commit + push results so nothing is lost if the CloudLab experiment expires.
# Never aborts the sweep on git errors.
push_results() {
  git add cloudlab/results/ >/dev/null 2>&1
  if git commit -q -m "Auto-save sweep results: $1" >/dev/null 2>&1; then
    git pull -q --rebase >/dev/null 2>&1
    if git push -q >/dev/null 2>&1; then
      echo "[git] pushed results ($1)" | tee -a "$LOG"
    else
      echo "[git] PUSH FAILED ($1) - results are committed locally" | tee -a "$LOG"
    fi
  fi
}

total=$(( $(wc -w <<< "$ALGOS") * $(wc -w <<< "$MODES") * $(wc -w <<< "$CLIENTS") * REPS ))
n=0
echo "Sweep: modes=[$MODES] algos=[$ALGOS] clients=[$CLIENTS] reps=$REPS -> $total runs (~$((total * 2)) min)" | tee -a "$LOG"

for rep in $(seq 1 "$REPS"); do
  for mode in $MODES; do
    for algo in $ALGOS; do
      for c in $CLIENTS; do
        n=$((n + 1))
        echo "=== [$n/$total] $(date '+%F %T') mode=$mode algo=$algo clients=$c rep=$rep ===" | tee -a "$LOG"
        # A failing run must not stop the sweep
        python3 cloudlab/distributed_orchestrator.py "$mode" "$algo" "$c" 2>&1 | tee -a "$LOG" || true
      done
      push_results "mode=$mode algo=$algo rep=$rep"
    done
  done
done

echo "=== Sweep finished $(date '+%F %T') ===" | tee -a "$LOG"
# Bouncy Castle 1.77 x 1.87 campaign: the results are in cloudlab/results/bc_versions
for csv in cloudlab/results/bc_versions/latency_throughput_bc*.csv; do
  [ -f "$csv" ] && { echo "--- $csv"; column -s, -t "$csv"; } | tee -a "$LOG"
done
push_results "final"

#!/usr/bin/env bash
# Unattended latency/throughput sweep of the two scenarios. Run inside tmux.
#   Scenario A "PQC on view change": useSignatures=0 (MACs on the normal path,
#              replicas sign ACCEPT proofs used by view change)
#   Scenario B "Zero trust":         useSignatures=1 (every client request signed too)
#
# For each (mode, algorithm) the number of clients is scaled to build the
# latency x throughput curve. Results: cloudlab/results/latency_throughput.csv
#
# Override with env vars, e.g.:
#   ALGOS="ML-DSA-44 Falcon-512" MODES="1" CLIENTS="40 400 1600" REPS=2 ./cloudlab/run_scenarios.sh

cd "$(dirname "$0")/.." || exit 1

ALGOS=${ALGOS:-"RSA ECDSA Falcon-512 Falcon-1024 ML-DSA-44 ML-DSA-65 ML-DSA-87"}
MODES=${MODES:-"0 1"}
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
        # A failing run must not stop the sweep; retry once (exit code 2 = no client throughput)
        python3 cloudlab/distributed_orchestrator.py "$mode" "$algo" "$c" 2>&1 | tee -a "$LOG"
        if [ "${PIPESTATUS[0]}" -ne 0 ]; then
          echo "[retry] mode=$mode algo=$algo clients=$c failed, retrying once" | tee -a "$LOG"
          python3 cloudlab/distributed_orchestrator.py "$mode" "$algo" "$c" 2>&1 | tee -a "$LOG" || true
        fi
      done
      push_results "mode=$mode algo=$algo rep=$rep"
    done
  done
done

echo "=== Sweep finished $(date '+%F %T') ===" | tee -a "$LOG"
column -s, -t cloudlab/results/latency_throughput.csv | tee -a "$LOG"
python3 cloudlab/plot_latency_throughput.py 2>&1 | tee -a "$LOG" || true
python3 cloudlab/plot_latency_throughput.py --lat p99 2>&1 | tee -a "$LOG" || true
push_results "final (plots)"

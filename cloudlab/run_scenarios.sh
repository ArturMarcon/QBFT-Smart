#!/usr/bin/env bash
# Unattended sweep of the two scenarios. Run inside tmux.
#   Scenario A "PQC on view change": useSignatures=0 (MACs on the normal path,
#              signatures only on view-change / sync proofs)
#   Scenario B "Zero trust":         useSignatures=1 (every client request signed)
#
# Override with env vars, e.g.:
#   ALGOS="ML-DSA-44 Falcon-512" MODES="1" REPS=5 ./cloudlab/run_scenarios.sh

cd "$(dirname "$0")/.." || exit 1

ALGOS=${ALGOS:-"RSA ECDSA Falcon-512 Falcon-1024 ML-DSA-44 ML-DSA-65 ML-DSA-87"}
MODES=${MODES:-"0 1"}
REPS=${REPS:-3}

mkdir -p cloudlab/results
LOG="cloudlab/results/sweep_$(date +%Y%m%d-%H%M%S).log"

total=$(( $(wc -w <<< "$ALGOS") * $(wc -w <<< "$MODES") * REPS ))
n=0
echo "Sweep: modes=[$MODES] algos=[$ALGOS] reps=$REPS -> $total runs" | tee -a "$LOG"

for rep in $(seq 1 "$REPS"); do
  for mode in $MODES; do
    for algo in $ALGOS; do
      n=$((n + 1))
      echo "=== [$n/$total] $(date '+%F %T') mode=$mode algo=$algo rep=$rep ===" | tee -a "$LOG"
      # A failing run must not stop the sweep
      python3 cloudlab/distributed_orchestrator.py "$mode" "$algo" 2>&1 | tee -a "$LOG" || true
    done
  done
done

echo "=== Sweep finished $(date '+%F %T') ===" | tee -a "$LOG"
column -s, -t cloudlab/results/distributed_results.csv | tee -a "$LOG"

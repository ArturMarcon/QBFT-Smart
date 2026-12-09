#!/usr/bin/env bash
# Whole Bouncy Castle 1.77 x 1.87 campaign on 5 nodes (replicas 10.10.1.1-4, clients and
# coordinator on 10.10.1.17), in the order of TCC_plano_bc187.md. Run inside tmux on the client:
#   ./cloudlab/run_bc_campaign_5nodes.sh 2>&1 | tee cloudlab/results/bc_versions/campaign_$(date +%Y%m%d-%H%M%S).log
# Mode 3 is left out: with a single client node it is bound by the clients.

cd "$(dirname "$0")/.." || exit 1
export CLIENT_NODES=${CLIENT_NODES:-10.10.1.17}
export GIT_TERMINAL_PROMPT=0
mkdir -p cloudlab/results/bc_versions

step() { echo; echo "########## $(date '+%F %T') $*"; }

# Microbenchmarks first, while the replicas are idle, one program per node
step "microbenchmarks M1-M4"
MICRO=$PWD/cloudlab/run_micro_bc.sh
ssh -o BatchMode=yes 10.10.1.1 "$MICRO M1 2" &
ssh -o BatchMode=yes 10.10.1.2 "$MICRO M3 1" &
ssh -o BatchMode=yes 10.10.1.3 "$MICRO M4 2 && $MICRO M2 1" &
wait
git add cloudlab/results/bc_versions/micro && git commit -q -m "BC 1.77 x 1.87: microbenchmarks" && git pull -q --rebase && git push -q

step "A: Mode 1, 2 repetitions"
MODES="1" REPS=2 ./cloudlab/run_bc_compare.sh
step "B: Modes 0 and 2 with 1600 clients, 2 repetitions"
MODES="0 2" CLIENTS="1600" REPS=2 ./cloudlab/run_bc_compare.sh
step "C: SLH-DSA"
ALGOS="SPHINCS+-SHA-128f" MODES="0 2" CLIENTS="4 40 200 800 1600" ./cloudlab/run_bc_compare.sh
ALGOS="SPHINCS+-SHA-128f" MODES="1" CLIENTS="4 20 100 400" ./cloudlab/run_bc_compare.sh
ALGOS="SLH-DSA" MODES="0" CLIENTS="4 100 400" ./cloudlab/run_bc_compare.sh
step "E: Mode 1, 3rd repetition (1.77 first)"
BC_FIRST=1.77 MODES="1" REPS=1 ./cloudlab/run_bc_compare.sh

step "campaign finished"
git add cloudlab/results && git commit -q -m "BC 1.77 x 1.87: final results" ; git pull -q --rebase && git push -q

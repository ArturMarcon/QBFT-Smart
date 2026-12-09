#!/usr/bin/env bash
# Bouncy Castle 1.77 x 1.87 on the same nodes: runs run_scenarios.sh once per build and
# repetition, alternating which build goes first, so that drift in the cluster affects both.
# Run inside tmux. The 1.77 build is the experiments branch checked out next to this one:
#   git worktree add ../QBFT-Smart-bc177 experiments && (cd ../QBFT-Smart-bc177 && ./gradlew installDist)
#
# Same variables as run_scenarios.sh (ALGOS, MODES, CLIENTS), e.g.:
#   MODES="1" REPS=2 ./cloudlab/run_bc_compare.sh

cd "$(dirname "$0")/.." || exit 1

BC187_DIST=${BC187_DIST:-$PWD/build/install/QBFT-Smart}
BC177_DIST=${BC177_DIST:-$(dirname "$PWD")/QBFT-Smart-bc177/build/install/QBFT-Smart}
REPS=${REPS:-1}
# Build that goes first in the 1st repetition (1.87 by default); the order alternates after that
[ "${BC_FIRST:-1.87}" = "1.77" ] && SHIFT=1 || SHIFT=0

for dist in "$BC187_DIST" "$BC177_DIST"; do
  if ! ls "$dist"/lib/bcprov-jdk18on-*.jar >/dev/null 2>&1; then
    echo "[ERROR] no build in $dist (run ./gradlew installDist there)"
    exit 1
  fi
done

for rep in $(seq 1 "$REPS"); do
  if [ $(((rep + SHIFT) % 2)) -eq 1 ]; then order="$BC187_DIST $BC177_DIST"; else order="$BC177_DIST $BC187_DIST"; fi
  for dist in $order; do
    echo "##### rep $rep/$REPS: $(basename "$dist"/lib/bcprov-jdk18on-*.jar .jar) ($dist)"
    DIST_DIR="$dist" REPS=1 ./cloudlab/run_scenarios.sh
  done
done

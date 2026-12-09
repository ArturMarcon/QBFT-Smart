#!/usr/bin/env bash
# Runs one microbenchmark on this node with both Bouncy Castle builds, alternating which goes
# first in each repetition. Run it on an idle node (no sweep running on it).
#   ./cloudlab/run_micro_bc.sh <M1|M2|M3|M4> [reps=2]
# Output: cloudlab/results/bc_versions/micro/<M>_bc<version>_<date>_<host>_<rep>.txt

cd "$(dirname "$0")/.." || exit 1

case "$1" in
  M1) CLASS=bftsmart.tom.util.CryptoCpuBenchmark ;;
  M2) CLASS=bftsmart.tom.util.PaddingDecouplingExperiment ;;
  M3) CLASS=bftsmart.tom.util.MultiThreadAndBatchCryptoBenchmark ;;
  M4) CLASS=bftsmart.tom.util.ViewChangeCryptoBenchmark ;;
  *) echo "Usage: $0 <M1|M2|M3|M4> [reps=2]"; exit 1 ;;
esac
REPS=${2:-2}

BC187_DIST=${BC187_DIST:-$PWD/build/install/QBFT-Smart}
BC177_DIST=${BC177_DIST:-$(dirname "$PWD")/QBFT-Smart-bc177/build/install/QBFT-Smart}
OUT=$PWD/cloudlab/results/bc_versions/micro
mkdir -p "$OUT"
D=$(date +%Y%m%d)
HOST=$(hostname -s)

for rep in $(seq 1 "$REPS"); do
  if [ $((rep % 2)) -eq 1 ]; then order="$BC187_DIST $BC177_DIST"; else order="$BC177_DIST $BC187_DIST"; fi
  for dist in $order; do
    jar=$(basename "$dist"/lib/bcprov-jdk18on-*.jar .jar)
    version=${jar#bcprov-jdk18on-}
    file="$OUT/${1}_bc${version}_${D}_${HOST}_${rep}.txt"
    echo "=== $(date '+%F %T') $1 Bouncy Castle $version, rep $rep/$REPS -> $file"
    (cd "$dist" && ./smartrun.sh "$CLASS") > "$file" 2>&1
  done
done
echo "=== $(date '+%F %T') $1 finished"

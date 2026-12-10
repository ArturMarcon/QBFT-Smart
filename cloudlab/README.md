# CloudLab experiments

Scripts used to run the distributed experiments of the TCC on CloudLab. The
coordinator node starts the replicas and the load generators over SSH, collects
the results and appends one line per run to `results/latency_throughput.csv`.

## Files

| File | Purpose |
|---|---|
| `profile.py` | CloudLab profile (replicas plus a client node on a private LAN) |
| `bootstrap.sh` | installs Java and Python and sets up passwordless SSH between the nodes |
| `distributed_orchestrator.py` | runs one configuration (mode, profile, clients, replicas) |
| `run_scenarios.sh` | campaigns C1, C5, C6 and C7 |
| `run_cluster_scale.sh` | campaign C2 and the N = 7 runs of C5 and C6 |
| `run_saturation_curve_n7.py` | campaign C3 |
| `run_fault_injection_view_change.py` | campaign C4 (leader failure) |
| `monitor.py` | CPU and network sampling on each node |
| `plot_*.py` | plots from the CSV files in `results/` |
| `orchestrator.py` | earlier single-script runner (N up to 16), not used for the TCC results |
| `results/` | raw results and campaign logs |

## Setup

1. Instantiate `profile.py` on CloudLab. The TCC runs used `c220g5` machines in
   Wisconsin.
2. On the coordinator node, clone the repository, run `cloudlab/bootstrap.sh`
   and build with `./gradlew installDist`.
3. Check the paths and addresses at the top of `distributed_orchestrator.py`:
   `REMOTE_DIR` points to the shared project directory of the experiment, and
   `CLIENT_NODES` (also settable as an environment variable) lists the load
   generators. Replicas are `10.10.1.1` onwards.
4. Generate the keys of each profile inside `build/install/QBFT-Smart`:

       ./smartrun.sh bftsmart.tom.util.PQCKeyGenerator <profile> <count>

## Running

One configuration (mode 0 to 3; clients default to 1600, replicas to 4):

    python3 cloudlab/distributed_orchestrator.py <mode> <profile> [clients] [replicas]

Full campaigns use the scripts in the table above. They accept the environment
variables `ALGOS`, `MODES`, `CLIENTS`, `REPS` and, in `run_cluster_scale.sh`,
`CLUSTER_SIZES`. The orchestrator also reads `KEY_CACHE=false` (key cache off,
results in `latency_throughput_nocache.csv`) and `REQUEST_SIZE=<bytes>` (padded
requests, results in `latency_throughput_payload.csv`).

The orchestrator removes `config/currentView` and kills leftover JVMs on every
node before each run. Use the `client_ops_sec` column as the throughput.

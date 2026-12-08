"""Generate LaTeX table bodies (pt-BR number format) from the raw CSV.

Usage: python3 -I make_tables.py <repo_root> <out_dir>
Writes one .tex fragment per table into <out_dir>.
"""
import os
import sys
import re
import glob
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import micro

REPO, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)

df = pd.read_csv(os.path.join(REPO, "cloudlab/results/latency_throughput.csv"), dtype={"timestamp": str})
df["date"] = df.timestamp.str[:8]
c1 = df[df.date == "20261012"]
c2 = df[df.date == "20261029"]
c5 = df[df.date == "20261111"]  # C5 (Mode 1 with key cache, Modes 0/2 references) and C6 (Mode 3)
ALGS = ["RSA", "ECDSA", "Falcon-512", "Falcon-1024", "ML-DSA-44", "ML-DSA-65", "ML-DSA-87"]
NAME = {"RSA": "RSA-2048", "ECDSA": "ECDSA", "Falcon-512": "Falcon-512", "Falcon-1024": "Falcon-1024",
        "ML-DSA-44": "ML-DSA-44", "ML-DSA-65": "ML-DSA-65", "ML-DSA-87": "ML-DSA-87"}
VERIFY = micro.verify_us(REPO)
SIG = micro.SIG

def br(x, nd=0):
    s = f"{x:,.{nd}f}"
    return s.replace(",", "X").replace(".", "{,}" if False else ",").replace("X", ".")


def pct(x):
    return f"{x:.0f}\\%"


def write(name, text):
    with open(os.path.join(OUT, name), "w") as f:
        f.write(text)


# ---------------------------------------------------------------- T: peaks C1
g = c1[c1.clients == 1600].groupby(["mode", "algorithm"]).client_ops_sec.mean()
rows = []
for a in ALGS:
    cells = [NAME[a]]
    for m in (0, 1, 2):
        v = g.loc[(m, a)]
        r = v / g.loc[(m, "ECDSA")] * 100
        cells += [br(v), pct(r)]
    rows.append(" & ".join(cells) + " \\\\")
write("tab_pico.tex", "\n".join(rows) + "\n")

# p99 at 1600 clients (C1)
g99 = c1[c1.clients == 1600].groupby(["mode", "algorithm"])[["lat_avg_ms", "lat_p99_ms"]].mean()
rows = []
for a in ALGS:
    cells = [NAME[a]]
    for m in (0, 1, 2):
        cells += [br(g99.loc[(m, a)].lat_avg_ms, 1), br(g99.loc[(m, a)].lat_p99_ms, 1)]
    rows.append(" & ".join(cells) + " \\\\")
write("tab_lat1600.tex", "\n".join(rows) + "\n")

# ---------------------------------------------------------------- T: Mode 1 decomposition
e = c1[c1["mode"] == 1]
plat = e[e.clients >= 400].groupby("algorithm").client_ops_sec.mean()
plat["RSA"] = e[(e.algorithm == "RSA") & (e.clients >= 800)].client_ops_sec.mean()
rows = []
for a in ALGS:
    X = plat[a]
    D = 1e6 / X
    v = VERIFY[a]
    rows.append(" & ".join([NAME[a], br(X), br(D), br(v, 1), br(D - v), br(D / v, 2).replace(",", "{,}") if False else br(D / v, 2)]) + " \\\\")
write("tab_gargalo.tex", "\n".join(rows) + "\n")

# ---------------------------------------------------------------- T: scalability C2
rows = []
p = c2.pivot_table(index="algorithm", columns=["mode", "n"], values="client_ops_sec")
for a in ALGS:
    cells = [NAME[a]]
    for m in (0, 1, 2):
        v4, v7, v10 = p.loc[a, (m, 4)], p.loc[a, (m, 7)], p.loc[a, (m, 10)]
        ch = (v10 / v4 - 1) * 100
        sign = "+" if ch >= 0 else "$-$"
        cells += [br(v4), br(v10), f"{sign}{abs(ch):.0f}\\%"]
    rows.append(" & ".join(cells) + " \\\\")
write("tab_escala.tex", "\n".join(rows) + "\n")

# ---------------------------------------------------------------- T: bytes per op (Mode 1, C2)
d = c2[c2["mode"] == 1].copy()
d["Bop"] = d.leader_tx_MBps * 1e6 / d.client_ops_sec
pb = d.pivot_table(index="algorithm", columns="n", values="Bop")
rows = []
for a in ALGS:
    y = pb.loc[a].values
    s, b = np.polyfit(np.array([3, 6, 9]), y, 1)
    rows.append(" & ".join([NAME[a], br(SIG[a]), br(y[0] / 1000, 1), br(y[1] / 1000, 1), br(y[2] / 1000, 1),
                            br(s / 1000, 2), br(2 * SIG[a] / 1000, 2)]) + " \\\\")
write("tab_bytes.tex", "\n".join(rows) + "\n")
# leader tx MB/s in mode 1 for N=10 and modes 0/2 bytes per op ranges
mx = c2[c2["mode"] == 1].pivot_table(index="algorithm", columns="n", values="leader_tx_MBps")
print("Mode1 leader tx MB/s:\n", mx.round(1))
for m in (0, 2):
    q = c2[c2["mode"] == m].copy()
    q["Bop"] = q.leader_tx_MBps * 1e6 / q.client_ops_sec
    print(f"mode {m} B/op range by N:", q.groupby("n").Bop.agg(["min", "max"]).round(0).to_dict())

# ---------------------------------------------------------------- Appendix: full C1 tables
for m in (0, 1, 2):
    x = c1[c1["mode"] == m]
    t = x.groupby(["algorithm", "clients"]).client_ops_sec.mean().unstack()
    l = x.groupby(["algorithm", "clients"]).lat_avg_ms.mean().unstack()
    rows = []
    for a in ALGS:
        rows.append(" & ".join([NAME[a]] + [br(v) for v in t.loc[a].values]) + " \\\\")
    write(f"apx_thr_m{m}.tex", "\n".join(rows) + "\n")
    rows = []
    for a in ALGS:
        rows.append(" & ".join([NAME[a]] + [br(v, 1) for v in l.loc[a].values]) + " \\\\")
    write(f"apx_lat_m{m}.tex", "\n".join(rows) + "\n")

# ---------------------------------------------------------------- Appendix: resources at 1600 clients (C1)
r = c1[c1.clients == 1600].groupby(["mode", "algorithm"])[["leader_cpu_pct", "clients_cpu_avg_pct", "leader_tx_MBps", "leader_rx_MBps"]].mean()
rows = []
for a in ALGS:
    cells = [NAME[a]]
    for m in (0, 1, 2):
        cells += [br(r.loc[(m, a)].leader_cpu_pct, 1), br(r.loc[(m, a)].leader_tx_MBps, 1)]
    rows.append(" & ".join(cells) + " \\\\")
write("apx_recursos.tex", "\n".join(rows) + "\n")
rows = []
for a in ALGS:
    cells = [NAME[a]] + [br(r.loc[(m, a)].clients_cpu_avg_pct, 1) for m in (0, 1, 2)]
    rows.append(" & ".join(cells) + " \\\\")
write("apx_cpu_clientes.tex", "\n".join(rows) + "\n")


def ratio_fmt(x):
    return br(x, 1) if x >= 10 else br(x, 2)


# ---------------------------------------------------------------- T: M1 (Table 6.1)
M1 = micro.m1(REPO)
es, ev = M1["ECDSA"]
LBL = dict(NAME, ECDSA="ECDSA (secp256k1)")
rows = []
for a in ["RSA", "ECDSA", None, "Falcon-512", "Falcon-1024", "ML-DSA-44", "ML-DSA-65", "ML-DSA-87",
          "SLH-DSA-128s", "SLH-DSA-128f"]:
    if a is None:
        rows.append("\\midrule")
        continue
    sg, vf = M1[a]
    rows.append(" & ".join([LBL.get(a, a), br(SIG[a]), br(sg, 1), br(vf, 1), br(sg / es, 1),
                            br(vf / ev, 2)]) + " \\\\")
write("tab_micro.tex", "\n".join(rows) + "\n")
print("SunEC sign/verify us:", M1["SunEC"], "x BC:", round(M1["SunEC"][0] / es, 2), round(M1["SunEC"][1] / ev, 2))

# ---------------------------------------------------------------- T: M2
M2 = micro.m2(REPO)
rows = []
for a, label in [("SemCripto", "Sem criptografia"), ("RSA", "RSA-2048"), ("ECDSA", "ECDSA"),
                 ("Falcon-512", "Falcon-512"), ("ML-DSA-44", "ML-DSA-44"), ("ML-DSA-87", "ML-DSA-87")]:
    n = M2[(a, "NATURAL")]
    cells = [label, br(n[0]), br(n[1]), br(n[2], 1)]
    pd_ = M2[(a, "PADDED")]
    cells += ["---", "---"] if n[0] == pd_[0] else [br(pd_[1]), br(pd_[2], 1)]
    rows.append(" & ".join(cells) + " \\\\")
write("tab_padding.tex", "\n".join(rows) + "\n")
for a in ["RSA", "ECDSA", "Falcon-512", "ML-DSA-44", "ML-DSA-87"]:
    print("M2 padded/natural", a, round(M2[(a, "PADDED")][2] / M2[(a, "NATURAL")][2] - 1, 3))

# ---------------------------------------------------------------- T: M3 (text values)
THR, BATCH = micro.m3(REPO)
for a, v in THR.items():
    print("M3", a, "x16", round(v[16] / v[1], 2), "x20", round(v[20] / v[1], 2), "x40", round(v[40] / v[1], 2), "20t", round(v[20]))
for a, v in BATCH.items():
    print("M3 batch500", a, v[500], "ms ->", round(v[500] / 500 * 1000), "us each")

# ---------------------------------------------------------------- T: M4
M4 = micro.m4(REPO)
rows = []
for a in ["RSA", "ECDSA", None, "Falcon-512", "ML-DSA-44", "ML-DSA-87"]:
    if a is None:
        rows.append("\\midrule")
        continue
    cells = [NAME[a]]
    for n in (4, 7, 10):
        cells += [br(x, 2) for x in M4[a][n]]
    rows.append(" & ".join(cells) + " \\\\")
write("tab_viewchange.tex", "\n".join(rows) + "\n")
print("M4 SunEC totals:", [M4["SunEC"][n][2] for n in (4, 7, 10)])


# ---------------------------------------------------------------- BATCHSTATS (leader, steady state)
LOGS = os.path.join(REPO, "cloudlab/results/logs")
BPAT = re.compile(r"window_ms=(\d+) instances=(\d+) requests=(\d+)")


def batchstats(pattern, n=1):
    """(instances/s, mean batch, mean instance ms) over the 60 s window, from the leader log.
    With n > 1 runs (repetitions), the steady-state windows of all runs are pooled."""
    files = sorted(glob.glob(os.path.join(LOGS, pattern)))
    assert len(files) == n, (pattern, files)
    ss = []
    for f in files:
        rows_ = [tuple(map(int, m.groups())) for m in (BPAT.search(l) for l in open(f)) if m]
        ss += rows_[30:-3]  # skip the 30 s warm-up and the last windows, while clients leave
    w = sum(r[0] for r in ss); i = sum(r[1] for r in ss); q = sum(r[2] for r in ss)
    return 1000 * i / w, q / i, w / i


# ---------------------------------------------------------------- T: Mode 1 before/after the key cache (C1 x C5)
def plateau(x):
    p = x[x.clients >= 400].groupby("algorithm").client_ops_sec.mean()
    p["RSA"] = x[(x.algorithm == "RSA") & (x.clients >= 800)].client_ops_sec.mean()
    return p


s1 = plateau(c1[c1["mode"] == 1])
s5 = plateau(c5[c5["mode"] == 1])
rows = []
for a in ALGS:
    D = 1e6 / s5[a]
    proj = "---" if a in ("RSA", "ECDSA") else br(1e6 / (VERIFY[a] + 30))
    rows.append(" & ".join([NAME[a], br(s1[a]), proj, br(s5[a]), br(D), br(D - VERIFY[a]),
                            pct(s5[a] / s5["ECDSA"] * 100)]) + " \\\\")
    if a == "ECDSA":
        rows.append("\\midrule")
write("tab_c5.tex", "\n".join(rows) + "\n")
for a in ALGS:
    print(f"C5 {a}: gain {s5[a] / s1[a]:.2f}  D/v {1e6 / s5[a] / VERIFY[a]:.2f}  C1 proj %ECDSA {1e6 / (VERIFY[a] + 30) / s1['ECDSA'] * 100:.0f}"
          f"  proj err {s5[a] / (1e6 / (VERIFY[a] + 30)) - 1:+.3f}")
r16 = c5[(c5["mode"] == 1) & (c5.clients == 1600)].groupby("algorithm").client_ops_sec.agg(["min", "max", "median"])
print("C5 1600 spread:", ((r16["max"] - r16["min"]) / r16["median"]).round(3).to_dict())
for m in (0, 2):
    a_ = c1[(c1["mode"] == m) & (c1.clients == 1600)].groupby("algorithm").client_ops_sec.mean()
    b_ = c5[(c5["mode"] == m) & (c5.clients == 1600)].groupby("algorithm").client_ops_sec.median()
    print(f"C5/C1 mode {m}:", (b_[ALGS] / a_[ALGS] - 1).round(3).to_dict())
nc = pd.read_csv(os.path.join(REPO, "cloudlab/results/latency_throughput_nocache.csv"), dtype={"timestamp": str})
print("no-cache control:", nc[["mode", "algorithm", "clients", "client_ops_sec"]].to_dict("records"))

# ---------------------------------------------------------------- T: Mode 3 (C6) and the payload control
m3runs = c5[(c5["mode"] == 3) & (c5.clients == 1600)]
M3COLS = ["client_ops_sec", "lat_avg_ms", "clients_cpu_avg_pct", "replicas_cpu_avg_pct", "leader_tx_MBps"]
m3 = m3runs.groupby("algorithm")[M3COLS].mean()  # mean of the two repetitions
NREP3 = m3runs.groupby("algorithm").size()
print("Mode 3 @1600 repetitions:", NREP3.to_dict())
print("Mode 3 @1600 per run:", m3runs.sort_values("timestamp").groupby("algorithm").client_ops_sec.apply(lambda s: [round(v) for v in s]).to_dict())
print("Mode 3 rep spread (max-min)/mean:", (m3runs.groupby("algorithm").client_ops_sec.agg(lambda s: (s.max() - s.min()) / s.mean())).round(3).to_dict())
r800 = c5[(c5["mode"] == 3) & (c5.clients == 800)].groupby("algorithm").client_ops_sec.agg(lambda s: (s.max() - s.min()) / s.mean())
print("Mode 3 @800 rep spread:", r800.round(3).to_dict())
print("Mode 3 ranges over runs: rcpu", m3runs[m3runs.algorithm.str.startswith("ML")].replicas_cpu_avg_pct.agg(["min", "max"]).round(1).tolist(),
      "ccpu ML/ECDSA", m3runs[m3runs.algorithm.str.startswith("ML") | (m3runs.algorithm == "ECDSA")].clients_cpu_avg_pct.agg(["min", "max"]).round(1).tolist(),
      "ccpu RSA/Falcon", m3runs[m3runs.algorithm.isin(["RSA", "Falcon-512", "Falcon-1024"])].clients_cpu_avg_pct.agg(["min", "max"]).round(1).tolist(),
      "tx ML", m3runs[m3runs.algorithm.str.startswith("ML")].leader_tx_MBps.agg(["min", "max"]).round(1).tolist())
m1_1600 = c5[(c5["mode"] == 1) & (c5.clients == 1600)].groupby("algorithm").client_ops_sec.median()
m0_1600 = c5[(c5["mode"] == 0) & (c5.clients == 1600)].groupby("algorithm").client_ops_sec.median()
ctl = pd.read_csv(os.path.join(REPO, "cloudlab/results/latency_throughput_payload.csv"), dtype={"timestamp": str}).set_index("algorithm")
rows = []
for a in ALGS:
    x = m3.loc[a]
    ips, b, ti = batchstats(f"20261111-*_N4_mode3_{a}_c1600_batchstats.log", n=NREP3[a])
    cells = [NAME[a], br(x.client_ops_sec), pct(x.client_ops_sec / m3.loc["ECDSA"].client_ops_sec * 100),
             br(x.client_ops_sec / m1_1600[a], 1), br(b), br(ti, 1), br(x.clients_cpu_avg_pct)]
    cells.append(br(ctl.loc[a].client_ops_sec) if a in ctl.index else "---")
    rows.append(" & ".join(cells) + " \\\\")
    if a == "ECDSA":
        rows.append("\\midrule")
    print(f"M3 {a}: inst/s {ips:.1f} batch {b:.0f} T {ti:.1f} ms  lat {x.lat_avg_ms:.1f}  rcpu {x.replicas_cpu_avg_pct:.0f} tx {x.leader_tx_MBps:.0f}"
          f"  %M0 {x.client_ops_sec / m0_1600[a] * 100:.0f}  C/(2T) {1600 / (2 * ti / 1000):.0f}")
write("tab_modo3.tex", "\n".join(rows) + "\n")
for a in ctl.index:
    sz = int(ctl.loc[a].request_size_B)
    ips, b, ti = batchstats(f"20261111-*_N4_mode0_{a}_c1600_req{sz}_batchstats.log")
    _, _, t0 = batchstats(f"20261111-08*_N4_mode0_{a}_c1600_batchstats.log") if a != "ML-DSA-87" else batchstats("20261111-090131_N4_mode0_ML-DSA-87_c1600_batchstats.log")
    mb = b * sz / 1e6
    print(f"control {a} ({sz} B): ops {ctl.loc[a].client_ops_sec:.0f} / mode3 {m3.loc[a].client_ops_sec:.0f} = {ctl.loc[a].client_ops_sec / m3.loc[a].client_ops_sec:.3f}"
          f"  batch {b:.0f} T {ti:.1f} ms (mode 0 {t0:.1f})  batch MB {mb:.2f}  extra ms/MB {(ti - t0) / mb:.1f}  client cpu {ctl.loc[a].clients_cpu_avg_pct:.1f}")

# ---------------------------------------------------------------- T: C4 (leader crash, 2026-11-11)
c4 = pd.read_csv(os.path.join(REPO, "cloudlab/results/view_change_c4_timestamped.csv"))
c4["stop"] = c4[["stop_r1_ms", "stop_r2_ms", "stop_r3_ms"]].max(axis=1)
c4["sync"] = c4.sync_ms - c4.stop
c4["resume"] = c4.first_propose_ms - c4.sync_ms
c4["after"] = c4.first_propose_ms - c4.stop
g4 = c4.groupby("algorithm")[["stop", "sync", "resume", "after", "first_propose_ms"]].median()
rows = []
for a in ["RSA", "ECDSA", None, "Falcon-512", "ML-DSA-44", "ML-DSA-65", "ML-DSA-87"]:
    if a is None:
        rows.append("\\midrule")
        continue
    x = g4.loc[a]
    rows.append(" & ".join([NAME[a], br(x.stop / 1000, 2), br(x.sync), br(x.resume / 1000, 2),
                            br(x.after / 1000, 2), br(x.first_propose_ms / 1000, 2)]) + " \\\\")
write("tab_c4.tex", "\n".join(rows) + "\n")
print(c4.groupby("algorithm")[["sync", "resume", "after"]].agg(["min", "max"]).round(0).to_string())
print("C4 overall: timeout", c4.first_timeout_ms.min(), c4.first_timeout_ms.max(), "stop", c4.stop.min(), c4.stop.max(),
      "fwd->stop", (c4[["stop_r1_ms", "stop_r2_ms", "stop_r3_ms"]].min(axis=1) - c4.first_timeout_ms).agg(["min", "max"]).tolist(),
      "stop spread", (c4.stop - c4[["stop_r1_ms", "stop_r2_ms", "stop_r3_ms"]].min(axis=1)).agg(["min", "max"]).tolist(),
      "total", c4.first_propose_ms.min(), c4.first_propose_ms.median(), c4.first_propose_ms.max())
print("ok")

# ---------------------------------------------------------------- Appendix: C5 (Mode 1 with key cache) and C6 (Mode 3)
for name, m, excl in (("apx_c5", 1, None), ("apx_c6", 3, ("ML-DSA-44", 400))):
    x = c5[(c5["mode"] == m) & c5.algorithm.isin(ALGS)]
    if excl:  # smoke test run, not part of the load curve
        x = x[~((x.algorithm == excl[0]) & (x.clients == excl[1]))]
    t = x.groupby(["algorithm", "clients"]).client_ops_sec.median().unstack()
    l = x.groupby(["algorithm", "clients"]).lat_avg_ms.median().unstack()
    print(name, "client levels:", list(t.columns))
    write(f"{name}_thr.tex", "\n".join(" & ".join([NAME[a]] + [br(v) for v in t.loc[a].values]) + " \\\\" for a in ALGS) + "\n")
    write(f"{name}_lat.tex", "\n".join(" & ".join([NAME[a]] + [br(v, 1) for v in l.loc[a].values]) + " \\\\" for a in ALGS) + "\n")
print("ok")

"""Generate LaTeX table bodies (pt-BR number format) from the raw CSV.

Usage: python3 -I make_tables.py <repo_root> <out_dir>
Writes one .tex fragment per table into <out_dir>.
"""
import os
import sys
import numpy as np
import pandas as pd

REPO, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)

df = pd.read_csv(os.path.join(REPO, "cloudlab/results/latency_throughput.csv"))
df["date"] = df.timestamp.str[:8]
c1 = df[df.date == "20261012"]
c2 = df[df.date == "20261029"]
ALGS = ["RSA", "ECDSA", "Falcon-512", "Falcon-1024", "ML-DSA-44", "ML-DSA-65", "ML-DSA-87"]
NAME = {"RSA": "RSA-2048", "ECDSA": "ECDSA", "Falcon-512": "Falcon-512", "Falcon-1024": "Falcon-1024",
        "ML-DSA-44": "ML-DSA-44", "ML-DSA-65": "ML-DSA-65", "ML-DSA-87": "ML-DSA-87"}
VERIFY = {"RSA": 65.7, "ECDSA": 207.2, "Falcon-512": 180.6, "Falcon-1024": 263.4,
          "ML-DSA-44": 224.9, "ML-DSA-65": 343.0, "ML-DSA-87": 562.7}
SIG = {"RSA": 256, "ECDSA": 70, "Falcon-512": 655, "Falcon-1024": 1268,
       "ML-DSA-44": 2420, "ML-DSA-65": 3309, "ML-DSA-87": 4627}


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
print("ok")

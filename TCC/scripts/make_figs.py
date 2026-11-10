"""Generate the data figures of the thesis from the raw experiment data.

Usage: python3 -I make_figs.py <repo_root> <out_fig_dir> <preview_dir>
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, LogLocator, NullFormatter, MaxNLocator
from style import (setup, save, br, br_formatter, ALGS, COLOR, MARKER, LABEL, SERIES1, RESID,
                   INK, INK2, MUTED, GRID, AXIS, CM, TEXTWIDTH)

REPO, OUT, PREV = sys.argv[1], sys.argv[2], sys.argv[3]
setup()

df = pd.read_csv(os.path.join(REPO, "cloudlab/results/latency_throughput.csv"))
df["date"] = df.timestamp.str[:8]
oct12 = df[df.date == "20261012"]
oct29 = df[df.date == "20261029"]

# --------------------------------------------------------------------------
# Microbenchmark values (c220g5, Xeon Silver 4114, 1 thread, 250-byte payload,
# 10,000 iterations after 2,000 warm-up) -- CryptoCpuBenchmark
# --------------------------------------------------------------------------
MICRO = [
    # name, sig bytes, sign us, verify us, family
    ("RSA-2048", 256, 1719.1, 65.7, "classico"),
    ("ECDSA (secp256k1)", 70, 176.5, 207.2, "classico"),
    ("Falcon-512", 655, 2003.3, 180.6, "pqc"),
    ("Falcon-1024", 1268, 4152.9, 263.4, "pqc"),
    ("ML-DSA-44", 2420, 448.8, 224.9, "pqc"),
    ("ML-DSA-65", 3309, 507.6, 343.0, "pqc"),
    ("ML-DSA-87", 4627, 804.1, 562.7, "pqc"),
    ("SLH-DSA-128f", 17088, 77869.4, 4444.7, "pqc"),
    ("SLH-DSA-128s", 7856, 1769249.5, 1613.9, "pqc"),
]
VERIFY_US = {"RSA": 65.7, "ECDSA": 207.2, "Falcon-512": 180.6, "Falcon-1024": 263.4,
             "ML-DSA-44": 224.9, "ML-DSA-65": 343.0, "ML-DSA-87": 562.7}
SIG_B = {"RSA": 256, "ECDSA": 70, "Falcon-512": 655, "Falcon-1024": 1268,
         "ML-DSA-44": 2420, "ML-DSA-65": 3309, "ML-DSA-87": 4627}


def fmt_us(v):
    if v >= 1e6:
        return br(v / 1e6, 2) + " s"
    if v >= 1e4:
        return br(v / 1e3, 1) + " ms"
    if v >= 1e3:
        return br(v / 1e3, 2) + " ms"
    return br(v, 0) + " µs"


def fig_micro():
    names = [m[0] for m in MICRO][::-1]
    sig = [m[1] for m in MICRO][::-1]
    sgn = [m[2] for m in MICRO][::-1]
    ver = [m[3] for m in MICRO][::-1]
    fig, axes = plt.subplots(1, 3, figsize=(TEXTWIDTH, 7.6 * CM), sharey=True)
    def tb(v):
        return {100: "100 B", 1e3: "1 kB", 1e4: "10 kB", 1e5: "100 kB"}.get(v, "")
    def tt(v):
        return {100: "100 µs", 1e3: "1 ms", 1e4: "10 ms", 1e5: "100 ms", 1e6: "1 s", 1e7: "10 s"}.get(v, "")
    panels = [
        (axes[0], sig, "Tamanho da\nassinatura", lambda v: br(v, 0) + " B", (40, 2.6e5), [100, 1e3, 1e4], tb),
        (axes[1], sgn, "Tempo de\nassinatura", fmt_us, (60, 6e7), [100, 1e4, 1e6], tt),
        (axes[2], ver, "Tempo de\nverificação", fmt_us, (30, 8e4), [100, 1e3, 1e4], tt),
    ]
    y = np.arange(len(names))
    for ax, vals, title, f, lim, ticks, tf in panels:
        ax.barh(y, vals, height=0.62, color=SERIES1, edgecolor="none")
        ax.set_xscale("log")
        ax.set_xlim(*lim)
        ax.set_title(title, loc="left", fontsize=8.5, color=INK, pad=4)
        ax.grid(axis="y", visible=False)
        ax.set_xticks(ticks)
        ax.xaxis.set_minor_formatter(NullFormatter())
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _, tf=tf: tf(v)))
        for yi, v in zip(y, vals):
            ax.text(v * 1.18, yi, f(v), va="center", ha="left", fontsize=6.8, color=INK2)
        ax.tick_params(axis="y", length=0)
    axes[0].set_yticks(y)
    axes[0].set_yticklabels(names)
    # separate classical from post-quantum
    for ax in axes:
        ax.axhline(len(names) - 2.5, color=AXIS, lw=0.6)
    fig.tight_layout(w_pad=1.0)
    save(fig, "micro_cripto", OUT, PREV)


def lt_curve(mode, name, logx=False, ylim=None, xlim=None):
    d = oct12[oct12["mode"] == mode]
    g = d.groupby(["algorithm", "clients"])[["client_ops_sec", "lat_avg_ms"]].mean().reset_index()
    fig, ax = plt.subplots(figsize=(TEXTWIDTH, 7.6 * CM))
    for a in ALGS:
        s = g[g.algorithm == a].sort_values("clients")
        x = s.client_ops_sec.values / 1000.0
        ax.plot(x, s.lat_avg_ms.values, color=COLOR[a], marker=MARKER[a], label=LABEL[a],
                markeredgecolor="white", markeredgewidth=0.6, markersize=5)
    ax.set_xlabel("Vazão medida nos clientes (mil operações/s)")
    ax.set_ylabel("Latência média (ms)")
    if logx:
        ax.set_xscale("log")
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: br(v, 1) if v < 1 else br(v, 0)))
        ax.xaxis.set_minor_formatter(NullFormatter())
        ax.set_xticks([0.2, 0.5, 1, 2, 5, 10, 15])
    else:
        ax.xaxis.set_major_formatter(br_formatter(0))
    ax.yaxis.set_major_formatter(br_formatter(0))
    if ylim:
        ax.set_ylim(*ylim)
    if xlim:
        ax.set_xlim(*xlim)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=4, handlelength=2.2,
              columnspacing=1.4, borderaxespad=0.3)
    fig.tight_layout()
    save(fig, name, OUT, PREV)


def fig_pico():
    d = oct12[oct12.clients == 1600].groupby(["mode", "algorithm"]).client_ops_sec.mean()
    fig, axes = plt.subplots(1, 3, figsize=(TEXTWIDTH, 6.0 * CM), sharey=True)
    titles = {0: "Modo 0", 1: "Modo 1", 2: "Modo 2"}
    y = np.arange(len(ALGS))[::-1]
    for ax, m in zip(axes, [0, 1, 2]):
        vals = np.array([d.loc[(m, a)] for a in ALGS]) / 1000.0
        ax.barh(y, vals, height=0.62, color=SERIES1, edgecolor="none")
        ax.set_title(titles[m], loc="left", fontsize=8, color=INK, pad=4)
        ax.grid(axis="y", visible=False)
        ax.tick_params(axis="y", length=0)
        top = vals.max()
        ax.set_xlim(0, top * 1.32)
        ax.xaxis.set_major_locator(MaxNLocator(4))
        ax.xaxis.set_major_formatter(br_formatter(0))
        for yi, v in zip(y, vals):
            ax.text(v + top * 0.03, yi, br(v, 1), va="center", ha="left", fontsize=6.8, color=INK2)
        ax.set_xlabel("mil operações/s", fontsize=7.5)
    axes[0].set_yticks(y)
    axes[0].set_yticklabels([LABEL[a] for a in ALGS])
    fig.tight_layout(w_pad=1.2)
    save(fig, "pico_vazao", OUT, PREV)


def fig_gargalo():
    e = oct12[oct12["mode"] == 1]
    plat = e[e.clients >= 400].groupby("algorithm").client_ops_sec.mean()
    plat["RSA"] = e[(e.algorithm == "RSA") & (e.clients >= 800)].client_ops_sec.mean()
    y = np.arange(len(ALGS))[::-1]
    D = np.array([1e6 / plat[a] for a in ALGS])
    V = np.array([VERIFY_US[a] for a in ALGS])
    fig, ax = plt.subplots(figsize=(TEXTWIDTH, 6.0 * CM))
    ax.barh(y, V, height=0.62, color=SERIES1, edgecolor="white", linewidth=0,
            label="Verificação isolada (microbenchmark, 1 thread)")
    ax.barh(y, D - V, left=V + 6, height=0.62, color=RESID, edgecolor="none",
            label="Custo adicional por operação no caminho sequencial")
    for yi, d_ in zip(y, D):
        ax.text(d_ + 14, yi, f"{br(d_, 0)} µs  ({br(1e6 / d_, 0)} op/s)", va="center", ha="left",
                fontsize=7, color=INK2)
    ax.set_yticks(y)
    ax.set_yticklabels([LABEL[a] for a in ALGS])
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, 1250)
    ax.xaxis.set_major_formatter(br_formatter(0))
    ax.set_xlabel("Tempo de serviço por operação no Modo 1, D = 1/X (µs)")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=1, borderaxespad=0.3)
    fig.tight_layout()
    save(fig, "gargalo_modo1", OUT, PREV)


def fig_bytes():
    d = oct29[oct29["mode"] == 1].copy()
    d["Bop"] = d.leader_tx_MBps * 1e6 / d.client_ops_sec / 1000.0
    fig, ax = plt.subplots(figsize=(TEXTWIDTH, 7.4 * CM))
    nn = np.array([4, 7, 10])
    nline = np.linspace(4, 10, 50)
    for a in ALGS:
        s = d[d.algorithm == a].sort_values("n")
        ax.plot(nline, (nline - 1) * 2 * SIG_B[a] / 1000.0, color=COLOR[a], lw=1.0, ls="-", alpha=0.45)
        ax.plot(s.n.values, s.Bop.values, color=COLOR[a], marker=MARKER[a], lw=0, markersize=6,
                markeredgecolor="white", markeredgewidth=0.6, label=LABEL[a])
        if a not in ("RSA", "ECDSA"):
            ax.text(10.25, s.Bop.values[-1], LABEL[a], va="center", ha="left", fontsize=7, color=INK2)
    ax.text(10.25, 3.2, "RSA-2048 e ECDSA", va="center", ha="left", fontsize=7, color=INK2)
    ax.set_xticks(nn)
    ax.set_xticklabels(["N = 4\n(f = 1)", "N = 7\n(f = 2)", "N = 10\n(f = 3)"])
    ax.set_xlim(3.6, 11.6)
    ax.set_ylabel("Bytes enviados pelo líder\npor operação (kB)")
    ax.yaxis.set_major_formatter(br_formatter(0))
    ax.plot([], [], color=MUTED, lw=1.0, alpha=0.7, label="Modelo (N − 1) · 2|σ|")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=4, borderaxespad=0.3,
              columnspacing=1.2)
    ax.grid(axis="x", visible=False)
    fig.tight_layout()
    save(fig, "bytes_por_op", OUT, PREV)


def fig_escala():
    fig, axes = plt.subplots(1, 3, figsize=(TEXTWIDTH, 6.6 * CM))
    titles = {0: "Modo 0", 1: "Modo 1", 2: "Modo 2"}
    for ax, m in zip(axes, [0, 1, 2]):
        d = oct29[oct29["mode"] == m]
        for a in ALGS:
            s = d[d.algorithm == a].sort_values("n")
            ax.plot(s.n.values, s.client_ops_sec.values / 1000.0, color=COLOR[a], marker=MARKER[a],
                    markeredgecolor="white", markeredgewidth=0.6, markersize=5, label=LABEL[a])
        ax.set_title(titles[m], loc="left", fontsize=8.5, color=INK, pad=4)
        ax.set_xticks([4, 7, 10])
        ax.set_xlim(3.4, 10.6)
        ax.set_xlabel("Número de réplicas (N)")
        ax.yaxis.set_major_formatter(br_formatter(0))
        ax.set_ylim(bottom=0)
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("Vazão (mil operações/s)")
    axes[1].set_ylim(0, 14)
    axes[0].set_ylim(0, 70)
    axes[2].set_ylim(0, 70)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", bbox_to_anchor=(0.5, 0.98), ncol=4, columnspacing=1.4)
    fig.tight_layout(w_pad=1.0)
    save(fig, "escala_n", OUT, PREV)


def fig_threads():
    th = [1, 4, 8, 16, 20, 32, 40]
    data = {
        "RSA": [15548, 60328, 107699, 135515, 170418, 248546, 302066],
        "ECDSA": [4117, 20187, 33631, 42657, 52566, 83829, 103825],
        "Falcon-512": [5157, 21028, 39163, 84967, 100738, 172821, 227260],
        "ML-DSA-44": [4093, 18610, 34616, 44730, 56207, 89063, 96519],
        "ML-DSA-87": [1726, 7069, 13735, 19752, 23999, 34977, 43098],
    }
    # Speedup = throughput with n threads / throughput with 1 thread (same run).
    # Small multiples: in an overlay the curves of ECDSA, ML-DSA-44 and ML-DSA-87
    # cross each other, and the fixed palette cannot separate every pair (validator, all pairs).
    fig, axes = plt.subplots(1, len(data), figsize=(TEXTWIDTH, 5.6 * CM), sharey=True)
    for i, (ax, (a, v)) in enumerate(zip(axes, data.items())):
        sp = np.array(v) / v[0]
        ax.plot([1, 40], [1, 40], color=MUTED, lw=0.9, ls=(0, (3, 2)), zorder=1)
        ax.axvline(20, color=AXIS, lw=0.7, zorder=0)
        ax.plot(th, sp, color=COLOR[a], marker=MARKER[a], markeredgecolor="white",
                markeredgewidth=0.5, markersize=4.5, zorder=3)
        ax.annotate(br(sp[-1], 0) + "×", (th[-1], sp[-1]), xytext=(0, 4), textcoords="offset points",
                    ha="center", va="bottom", fontsize=7.5, color=INK)
        ax.set_title("ECDSA" if a == "ECDSA" else LABEL[a], loc="left", fontsize=8, color=INK, pad=4)
        ax.set_xticks([1, 20, 40])
        ax.set_xlim(-2, 44)
        ax.grid(axis="x", visible=False)
        if i == 0:
            ax.text(40, 36, "ideal", ha="right", va="bottom", fontsize=7, color=MUTED)
            ax.text(21, 49, "20 núcleos", ha="left", va="top", fontsize=7, color=MUTED)
    axes[0].set_ylim(0, 50)
    axes[0].set_yticks([0, 10, 20, 30, 40])
    axes[0].set_ylabel("Speedup (× 1 thread)")
    axes[len(axes) // 2].set_xlabel("Threads de verificação")
    fig.tight_layout(w_pad=0.8)
    save(fig, "threads", OUT, PREV)


fig_micro()
lt_curve(0, "lt_modo0", ylim=(0, 45), xlim=(0, 70))
lt_curve(1, "lt_modo1", logx=True, ylim=(0, 1550), xlim=(0.13, 16))
lt_curve(2, "lt_modo2", ylim=(0, 52), xlim=(0, 70))
fig_pico()
fig_gargalo()
fig_bytes()
fig_escala()
fig_threads()
print("ok")

"""Diagrams for the thesis (message flow and integration architecture).

Usage: python3 -I make_diagrams.py <out_fig_dir> <preview_dir>
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from style import setup, save, INK, INK2, MUTED, GRID, AXIS, CM, TEXTWIDTH

OUT, PREV = sys.argv[1], sys.argv[2]
setup()

ACCENT = "#2a78d6"      # signature generation
ACCENT2 = "#eb6834"     # signature verification
ACC_FILL = "#e3eefb"
ARROW = "#52514e"
ARROW_LIGHT = "#a9a8a1"


def arrow(ax, x0, y0, x1, y1, color=ARROW, lw=0.9, ms=6, z=2, ls="-"):
    a = FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=ms, color=color,
                        lw=lw, shrinkA=0, shrinkB=1.5, zorder=z, linestyle=ls)
    ax.add_patch(a)


def badge(ax, x, y, text, color):
    ax.text(x, y, text, ha="center", va="center", fontsize=7, color="white", fontweight="bold",
            zorder=6, bbox=dict(boxstyle="round,pad=0.22,rounding_size=0.35", fc=color, ec="white", lw=0.8))


def fluxo():
    fig, ax = plt.subplots(figsize=(TEXTWIDTH, 9.6 * CM))
    ax.set_xlim(-1.25, 6.9)
    ax.set_ylim(-1.55, 5.75)
    ax.axis("off")
    rows = {"Cliente": 5.0, "R0 (líder)": 4.0, "R1": 3.0, "R2": 2.0, "R3": 1.0}
    for name, y in rows.items():
        ax.plot([-0.2, 6.75], [y, y], color=AXIS, lw=0.8, zorder=1)
        ax.text(-0.3, y, name, ha="right", va="center", fontsize=8, color=INK)
    reps = [4.0, 3.0, 2.0, 1.0]
    # phase bands
    phases = [(-0.1, 1.05, "REQUEST"), (1.05, 2.3, "PROPOSE"), (2.3, 3.5, "WRITE"),
              (3.5, 4.7, "ACCEPT"), (4.7, 5.45, "execução"), (5.45, 6.75, "REPLY")]
    for i, (a, b, lab) in enumerate(phases):
        if i % 2 == 0:
            ax.axvspan(a, b, ymin=0.21, ymax=0.93, color="#f4f3ef", zorder=0, lw=0)
        ax.text((a + b) / 2, 5.5, lab, ha="center", va="center", fontsize=7.5, color=INK2)
    # REQUEST: client -> all replicas
    for y in reps:
        arrow(ax, 0.0, 5.0, 1.0, y)
    # PROPOSE: leader -> others
    for y in reps[1:]:
        arrow(ax, 1.2, 4.0, 2.2, y)
    # WRITE: all-to-all
    for ys in reps:
        for yd in reps:
            if ys != yd:
                arrow(ax, 2.4, ys, 3.4, yd, color=ARROW_LIGHT, lw=0.6, ms=4.5)
    # ACCEPT: all-to-all
    for ys in reps:
        for yd in reps:
            if ys != yd:
                arrow(ax, 3.6, ys, 4.6, yd, color=ARROW_LIGHT, lw=0.6, ms=4.5)
    # execution boxes
    for y in reps:
        ax.add_patch(FancyBboxPatch((4.82, y - 0.17), 0.5, 0.34, boxstyle="round,pad=0,rounding_size=0.06",
                                    fc="#ffffff", ec=ARROW, lw=0.7, zorder=3))
    # REPLY: replicas -> client
    for y in reps:
        arrow(ax, 5.55, y, 6.55, 5.0, color=ARROW, lw=0.7, ms=5)
    # badges: signature generation (A) and verification (V)
    badge(ax, 0.0, 5.0, "A1", ACCENT)
    for y in reps:
        badge(ax, 1.0, y, "V1", ACCENT2)
        badge(ax, 3.55, y, "A2", ACCENT)
        badge(ax, 5.07, y, "V2", ACCENT2)
    # legend / explanation
    items = [
        ("A1", ACCENT, "o cliente assina cada requisição (Modo 1)"),
        ("V1", ACCENT2, "a réplica verifica a assinatura do cliente em threads de rede, em paralelo (Modos 1 e 2)"),
        ("A2", ACCENT, "cada réplica assina sua mensagem ACCEPT, que compõe a prova da decisão (todos os modos)"),
        ("V2", ACCENT2, "a aplicação verifica a assinatura contida na carga útil, na thread de entrega (Modo 1)"),
    ]
    for i, (b, c, t) in enumerate(items):
        y = 0.25 - i * 0.43
        badge(ax, -0.95, y, b, c)
        ax.text(-0.72, y, t, ha="left", va="center", fontsize=7.3, color=INK2)
    save(fig, "fluxo_mensagens", OUT, PREV)


def box(ax, x, y, w, h, title, body="", new=False, fs=7.2):
    fc = ACC_FILL if new else "#ffffff"
    ec = ACCENT if new else ARROW
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.08", fc=fc, ec=ec,
                                lw=0.9, zorder=3))
    if body:
        ax.text(x + w / 2, y + h - 0.2, title, ha="center", va="top", fontsize=fs, color=INK,
                fontweight="bold", zorder=4)
        ax.text(x + w / 2, y + h - 0.6, body, ha="center", va="top", fontsize=fs - 0.5,
                color=INK2, zorder=4, linespacing=1.3)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center", fontsize=fs, color=INK,
                fontweight="bold", zorder=4)


def arq():
    fig, ax = plt.subplots(figsize=(TEXTWIDTH, 9.2 * CM))
    ax.set_xlim(0, 16)
    ax.set_ylim(0.1, 9.3)
    ax.axis("off")
    box(ax, 0.2, 7.6, 5.0, 1.5, "system.config", "useSignatures = 0, 1 ou 2\ncryptoProfile = ML-DSA-65", new=True)
    box(ax, 6.2, 7.6, 5.6, 1.5, "Configuration", "traduz o perfil em algoritmo JCA,\nprovedor e carregador de chaves", new=True)
    arrow(ax, 5.2, 8.35, 6.2, 8.35)
    box(ax, 0.2, 5.0, 5.0, 1.5, "TOMUtil", "getSigEngine(), signMessage(),\nverifySignature()", new=True)
    box(ax, 5.5, 5.0, 5.0, 1.5, "PQCKeyLoader", "config/keysPQC/<perfil>/\nchaves X.509 e PKCS#8", new=True)
    box(ax, 10.8, 5.0, 5.0, 1.5, "PQCKeyGenerator", "gera os pares de chaves\nantes da implantação", new=True)
    arrow(ax, 7.4, 7.6, 2.7, 6.5)
    arrow(ax, 9.0, 7.6, 8.0, 6.5)
    arrow(ax, 10.8, 5.75, 10.5, 5.75)
    box(ax, 0.2, 2.7, 15.6, 1.3, "Java Cryptography Architecture (java.security)",
        "provedores BC e BCPQC registrados dinamicamente na inicialização")
    arrow(ax, 2.7, 5.0, 2.7, 4.0)
    arrow(ax, 8.0, 5.0, 8.0, 4.0)
    box(ax, 0.2, 0.3, 5.0, 1.3, "SunRsaSign", "RSA-2048")
    box(ax, 5.5, 0.3, 5.0, 1.3, "Bouncy Castle (BC)", "ECDSA secp256k1")
    box(ax, 10.8, 0.3, 5.0, 1.3, "Bouncy Castle PQC", "ML-DSA · Falcon · SLH-DSA")
    for x in (2.7, 8.0, 13.3):
        arrow(ax, x, 2.7, x, 1.6)
    ax.add_patch(FancyBboxPatch((12.3, 8.2), 0.35, 0.3, boxstyle="round,pad=0,rounding_size=0.05", fc=ACC_FILL,
                                ec=ACCENT, lw=0.9))
    ax.text(12.8, 8.35, "criado ou alterado\nneste trabalho", ha="left", va="center", fontsize=7, color=INK2)
    save(fig, "arquitetura_integracao", OUT, PREV)


fluxo()
arq()
print("ok")
